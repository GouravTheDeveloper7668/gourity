import re
import time
import ctypes
import difflib
import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from PyQt6.QtCore import QThread, pyqtSignal
from config import ENGLISH_WAKE_WORDS, HINDI_WAKE_WORDS
from brain.intent_parser import IntentParser
from brain.voice_speaker import OriSpeaker


class GlobalEmergencyEscListener(QThread):
    """
    Global Windows Keyboard Listener that detects Double ESC press anywhere on the system.
    Immediately fires emergency_stop signal to abort active tasks and close/standby Ori.
    """
    emergency_stop = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.running = True
        self.user32 = ctypes.windll.user32
        self.VK_ESCAPE = 0x1B

    def run(self):
        last_esc_time = 0.0
        esc_pressed_before = False

        while self.running:
            try:
                # Check if ESC key is physically pressed down
                key_down = bool(self.user32.GetAsyncKeyState(self.VK_ESCAPE) & 0x8000)

                if key_down and not esc_pressed_before:
                    now = time.time()
                    # Double-tap detected: within 0.07s to 0.55s
                    if 0.07 < (now - last_esc_time) <= 0.55:
                        self.emergency_stop.emit()
                        last_esc_time = 0.0
                        time.sleep(0.35)  # debounce
                    else:
                        last_esc_time = now

                esc_pressed_before = key_down
            except Exception:
                pass

            self.msleep(20)

    def stop(self):
        self.running = False
        self.wait()


class OriVoiceEngineThread(QThread):
    volume_updated = pyqtSignal(int)
    wake_word_detected = pyqtSignal(str)
    command_listening = pyqtSignal(str, str)
    speech_started = pyqtSignal(str)
    speech_word_progress = pyqtSignal(int)
    execution_timed = pyqtSignal(float)           # Execution duration in seconds
    command_executed = pyqtSignal(str, str)
    session_closed = pyqtSignal(str)
    sleep_state_changed = pyqtSignal(bool)
    heard_debug = pyqtSignal(str)
    status_update = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, parser: IntentParser, device_index=None, use_custom_voice=False):
        super().__init__()
        self.running = True
        self.parser = parser
        self.db = parser.db
        self.use_custom_voice = use_custom_voice
        self.speaker = None
        self.device_index = device_index
        self.model = None
        self.mode = "SLEEP"
        self.manual_mute = False
        self.active_lang = "en"

    def terminate_active_task(self):
        """Emergency kill-switch to immediately abort any running task, multi-step actions, speech, and return Ori to Standby."""
        if self.parser and hasattr(self.parser, 'agent') and self.parser.agent:
            self.parser.agent.abort()
        if self.speaker:
            self.speaker.stop()
        self.mode = "SLEEP"
        self.sleep_state_changed.emit(True)
        self.session_closed.emit("Task Terminated — Ori in Standby")
        self.command_listening.emit("Ori Standby", "Task Terminated (Double ESC / Stop)")

    def set_manual_mute(self, muted: bool):
        self.manual_mute = muted
        if muted:
            self.mode = "SLEEP"
            self.sleep_state_changed.emit(True)
            self.status_update.emit("Mic Hard-Muted — Click Unmute to resume")
        else:
            self.sleep_state_changed.emit(True)
            self.status_update.emit('Sleep Mode (AI Muted) — Say "Hey Ori" or "Suniye Ji" to wake')

    def set_custom_voice(self, enabled: bool):
        self.use_custom_voice = enabled
        if self.speaker:
            if enabled:
                self.status_update.emit("Loading cloned voice...")
                self.speaker.enable_custom_voice()
                self.db.log_event("INFO", "Switched to Custom Cloned Voice")
                self.status_update.emit('Sleep Mode (My Voice) — Say "Hey Ori" or "Suniye Ji"')
            else:
                self.speaker.disable_custom_voice()
                self.db.log_event("INFO", "Switched to Default System Voice")
                self.status_update.emit('Sleep Mode (Default Voice) — Say "Hey Ori" or "Suniye Ji"')

    def _detect_wake_word_and_lang(self, heard_text: str):
        raw_lower = heard_text.lower().strip()
        if not raw_lower or len(raw_lower) < 3:
            return False, "en"

        for hw in HINDI_WAKE_WORDS:
            if hw in raw_lower:
                return True, "hi"

        clean_en = re.sub(r'[^a-z\s]', '', raw_lower).strip()
        words = clean_en.split()
        for target in ENGLISH_WAKE_WORDS:
            if target in words:
                return True, "en"

        for word in words:
            if len(word) >= 3:
                if difflib.get_close_matches(word, ENGLISH_WAKE_WORDS, n=1, cutoff=0.82):
                    return True, "en"

        return False, "en"

    def resample_and_boost(self, audio_data, native_sr):
        if native_sr != 16000:
            indices = np.linspace(0, len(audio_data) - 1, int(len(audio_data) * 16000 / native_sr))
            audio_16k = np.interp(indices, np.arange(len(audio_data)), audio_data).astype(np.float32)
        else:
            audio_16k = audio_data.copy()

        max_val = np.max(np.abs(audio_16k))
        if max_val > 0:
            audio_16k = (audio_16k / max_val) * 0.85
        return audio_16k

    def run(self):
        try:
            mode_label = "My Cloned Voice" if self.use_custom_voice else "Default Voice"
            self.status_update.emit(f"Starting Ori Engine ({mode_label})...")
            self.speaker = OriSpeaker(use_custom_voice=self.use_custom_voice)

            self.model = WhisperModel("base", device="cpu", compute_type="int8")

            dev_info = sd.query_devices(self.device_index, kind='input')
            native_sr = int(dev_info['default_samplerate'])
            self.db.log_event("INFO", f"Voice Engine Started on '{dev_info['name']}' ({mode_label})")

            self.sleep_state_changed.emit(True)
            self.status_update.emit('Sleep Mode (AI Muted) — Say "Hey Ori" or "Suniye Ji" to wake')

            wake_samples = int(native_sr * 1.35)
            audio_buffer = np.zeros(0, dtype=np.float32)
            latest_rms = 0.0

            def audio_callback(indata, frames, time_info, status):
                nonlocal audio_buffer, latest_rms
                if not self.running:
                    raise sd.CallbackStop()
                if self.manual_mute:
                    latest_rms = 0.0
                    self.volume_updated.emit(0)
                    return
                mono = indata[:, 0].copy()
                latest_rms = float(np.sqrt(np.mean(mono**2)))
                vol = min(int(latest_rms * 850), 100)
                self.volume_updated.emit(vol)
                audio_buffer = np.concatenate((audio_buffer, mono))

            with sd.InputStream(
                device=self.device_index,
                callback=audio_callback,
                channels=1,
                samplerate=native_sr,
                blocksize=1024
            ):
                while self.running:
                    if self.manual_mute:
                        audio_buffer = np.zeros(0, dtype=np.float32)
                        self.msleep(100)
                        continue

                    # ==========================================
                    # MODE 1: SLEEP MODE (VIDEOS / TALKS IGNORED)
                    # ==========================================
                    if self.mode == "SLEEP":
                        if len(audio_buffer) >= wake_samples:
                            segment = audio_buffer[:wake_samples]
                            audio_buffer = audio_buffer[int(wake_samples * 0.5):]

                            rms = float(np.sqrt(np.mean(segment**2)))
                            if rms > 0.009:
                                seg_16k = self.resample_and_boost(segment, native_sr)
                                segments, _ = self.model.transcribe(
                                    seg_16k,
                                    beam_size=1,
                                    initial_prompt="Hey Ori, Ori, Suno, Suniye ji, Madam ji",
                                    vad_filter=True,
                                    vad_parameters=dict(min_silence_duration_ms=250)
                                )
                                valid_texts = [s.text for s in segments if s.no_speech_prob < 0.50]
                                heard_text = " ".join(valid_texts).strip()

                                matched, detected_lang = self._detect_wake_word_and_lang(heard_text)
                                if matched:
                                    self.active_lang = detected_lang
                                    self.db.log_event("WAKE_UP", f"Wake-up triggered ({detected_lang.upper()}): '{heard_text}'")
                                    self.sleep_state_changed.emit(False)
                                    self.wake_word_detected.emit(heard_text)

                                    self.speaker.speak_wake_greeting(
                                        lang=self.active_lang,
                                        on_speech_start=self.speech_started.emit,
                                        on_word_progress=self.speech_word_progress.emit
                                    )

                                    self.command_listening.emit("Ori Active — Listening...", 'Speak now (Say "Close Ori" to sleep)')
                                    audio_buffer = np.zeros(0, dtype=np.float32)
                                    self.mode = "COMMAND"

                    # ==========================================
                    # MODE 2: CONTINUOUS CONVERSATION SESSION
                    # ==========================================
                    elif self.mode == "COMMAND":
                        last_activity_time = time.time()
                        asked_30s_prompt = False

                        while self.running and self.mode == "COMMAND" and not self.manual_mute:
                            speech_threshold = 0.006
                            silence_ticks = 0
                            max_silence_ticks = 45
                            user_started_speaking = False
                            audio_buffer = np.zeros(0, dtype=np.float32)

                            while self.running and self.mode == "COMMAND" and not self.manual_mute:
                                self.msleep(30)
                                idle_elapsed = time.time() - last_activity_time

                                # 1. 30 Seconds tak chup rehne par sirf ek baar "Anything else, sir?" / "Aur kuch sir?" poochhna
                                if not user_started_speaking and not asked_30s_prompt and idle_elapsed >= 30.0:
                                    asked_30s_prompt = True
                                    prompt_msg = "Aur kuch sir?" if self.active_lang == "hi" else "Anything else, sir?"
                                    self.speaker.speak_text(
                                        prompt_msg,
                                        lang=self.active_lang,
                                        on_speech_start=self.speech_started.emit,
                                        on_word_progress=self.speech_word_progress.emit
                                    )
                                    audio_buffer = np.zeros(0, dtype=np.float32)
                                    self.command_listening.emit("Ori Active — Listening...", 'Say "Close Ori" to sleep')

                                # 2. 60 Seconds total idle par "Goodbye sir" bolkar Sleep/Mute mode mein jana
                                if not user_started_speaking and idle_elapsed >= 60.0:
                                    self.db.log_event("INFO", "60s inactivity — Mic entered Sleep/Mute mode")
                                    self.speaker.speak_text(
                                        "Goodbye sir",
                                        lang=self.active_lang,
                                        on_speech_start=self.speech_started.emit,
                                        on_word_progress=self.speech_word_progress.emit
                                    )
                                    self.session_closed.emit("Goodbye sir — Mic Sleep Mode ON")
                                    self.sleep_state_changed.emit(True)
                                    self.mode = "SLEEP"
                                    break

                                if latest_rms > speech_threshold:
                                    if not user_started_speaking:
                                        user_started_speaking = True
                                        self.command_listening.emit("Hearing you...", "Keep speaking...")
                                    silence_ticks = 0
                                    last_activity_time = time.time()
                                    asked_30s_prompt = False
                                else:
                                    if user_started_speaking:
                                        silence_ticks += 1

                                if user_started_speaking and silence_ticks >= max_silence_ticks:
                                    break

                            if self.mode != "COMMAND" or self.manual_mute:
                                break

                            cmd_segment = audio_buffer.copy()
                            audio_buffer = np.zeros(0, dtype=np.float32)

                            if len(cmd_segment) > int(native_sr * 0.45):
                                exec_start = time.perf_counter()
                                self.command_listening.emit("Hearing you...", "Working...")

                                cmd_16k = self.resample_and_boost(cmd_segment, native_sr)
                                segments, _ = self.model.transcribe(
                                    cmd_16k,
                                    beam_size=2,
                                    initial_prompt="Suno na Chrome open karo, Yaad rakho mera favourite, Ek naya folder banao Project2026, Clean downloads, Filter PDF, Search file, Delete file, Volume 50, Mute karo, Battery kitni hai, Close Ori",
                                    vad_filter=True
                                )
                                valid_cmds = [s.text for s in segments if s.no_speech_prob < 0.6]
                                command_text = " ".join(valid_cmds).strip()

                                if not command_text:
                                    self.command_listening.emit("Ori Active — Listening...", 'Speak now (Say "Close Ori" to sleep)')
                                    continue

                                self.heard_debug.emit(f"[Active] {command_text}")

                                # Display user's voice text immediately and show Working
                                is_vis, _ = self.parser.is_vision_command(command_text)
                                if is_vis:
                                    self.command_listening.emit(f'"{command_text}"', "Viewing Screen & Working...")
                                else:
                                    self.command_listening.emit(f'"{command_text}"', "Working...")

                                result_msg, mode_type = self.parser.execute(
                                    command_text,
                                    lang=self.active_lang,
                                    on_progress=lambda title, sub: self.command_listening.emit(title, sub)
                                )
                                exec_duration = time.perf_counter() - exec_start
                                self.execution_timed.emit(exec_duration)

                                if mode_type == "CLOSE":
                                    self.speaker.speak_text(
                                        "Goodbye sir",
                                        lang=self.active_lang,
                                        on_speech_start=self.speech_started.emit,
                                        on_word_progress=self.speech_word_progress.emit
                                    )
                                    self.session_closed.emit("Goodbye sir — Mic Sleep Mode ON")
                                    self.sleep_state_changed.emit(True)
                                    self.mode = "SLEEP"
                                    break

                                elif mode_type in ["CHAT", "VISION"]:
                                    self.command_executed.emit(command_text, f"{result_msg} ({exec_duration:.2f}s)")
                                    # Direct poora answer bolega
                                    self.speaker.speak_text(
                                        result_msg,
                                        lang=self.active_lang,
                                        on_speech_start=self.speech_started.emit,
                                        on_word_progress=self.speech_word_progress.emit
                                    )
                                    last_activity_time = time.time()
                                    asked_30s_prompt = False
                                    tag = "Screen analyzed" if mode_type == "VISION" else "Answered"
                                    self.command_listening.emit("Ori Active — Listening...", f"{tag} in {exec_duration:.2f}s — Ask next question")

                                elif mode_type == "ACTION":
                                    self.command_executed.emit(command_text, f"{result_msg} ({exec_duration:.2f}s)")
                                    action_reply = f"Ho gaya sir, {result_msg}" if self.active_lang == "hi" else result_msg
                                    self.speaker.speak_text(
                                        action_reply,
                                        lang=self.active_lang,
                                        on_speech_start=self.speech_started.emit,
                                        on_word_progress=self.speech_word_progress.emit
                                    )
                                    last_activity_time = time.time()
                                    asked_30s_prompt = False
                                    self.command_listening.emit("Ori Active — Listening...", f"Done in {exec_duration:.2f}s — Speak next command")

                        audio_buffer = np.zeros(0, dtype=np.float32)
                        self.msleep(300)

                    self.msleep(25)

        except Exception as e:
            err_str = str(e)
            self.db.log_event("ERROR", err_str)
            self.error_occurred.emit(err_str)

    def stop(self):
        self.running = False
        self.wait()