import os
import re
import time
import wave
import threading
import winsound
import pyttsx3
from config import MY_VOICE_WAV, VOICE_CACHE_DIR


class OriSpeaker:
    def __init__(self, use_custom_voice: bool = False):
        self.tts_model = None
        self.use_custom_voice = use_custom_voice
        self.wake_en_cache = VOICE_CACHE_DIR / "wake_en.wav"
        self.wake_hi_cache = VOICE_CACHE_DIR / "wake_hi.wav"
        self._current_engine = None
        self._stop_requested = False

        if self.use_custom_voice:
            self.enable_custom_voice()

    def stop(self):
        """Immediately aborts any active playing audio or speech generation."""
        self._stop_requested = True
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
        if self._current_engine:
            try:
                self._current_engine.stop()
            except Exception:
                pass

    def enable_custom_voice(self):
        self.use_custom_voice = True
        if self.tts_model is None and os.path.exists(MY_VOICE_WAV):
            try:
                import torch
                import torchaudio
                import soundfile as sf
                from TTS.api import TTS

                def _soundfile_load(filepath, *args, **kwargs):
                    data, sr = sf.read(filepath, dtype="float32")
                    tensor = torch.from_numpy(data)
                    tensor = tensor.unsqueeze(0) if tensor.ndim == 1 else tensor.T
                    return tensor, sr

                torchaudio.load = _soundfile_load

                self.tts_model = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cpu")
                self._prepare_cached_greetings()
            except Exception as e:
                print(f"[OriSpeaker] XTTS load warning (using default TTS): {e}")

    def disable_custom_voice(self):
        self.use_custom_voice = False

    def _prepare_cached_greetings(self):
        if not self.tts_model or not os.path.exists(MY_VOICE_WAV):
            return

        if not os.path.exists(self.wake_en_cache):
            self.tts_model.tts_to_file(
                text="Hello sir, how can I help you?",
                speaker_wav=str(MY_VOICE_WAV),
                language="en",
                file_path=str(self.wake_en_cache)
            )

        if not os.path.exists(self.wake_hi_cache):
            self.tts_model.tts_to_file(
                text="Boliye sir, kya help kar sakti hoon?",
                speaker_wav=str(MY_VOICE_WAV),
                language="hi",
                file_path=str(self.wake_hi_cache)
            )

    def _detect_language(self, text: str) -> str:
        if re.search(r'[\u0900-\u097F]', text):
            return "hi"
        hindi_markers = ["sir", "boliye", "kya", "help", "kar", "sakti", "hoon", "ho", "gaya", "khol", "diya"]
        words = text.lower().split()
        if sum(1 for w in words if w in hindi_markers) >= 2:
            return "hi"
        return "en"

    def _play_wav_with_word_sync(self, wav_path: str, text: str, on_word_progress=None):
        """WAV file play karte hue exact audio duration ke hisaab se word index emit karta hai"""
        words = text.split()
        duration = 1.5
        try:
            with wave.open(str(wav_path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    duration = frames / float(rate)
        except Exception:
            duration = max(1.0, len(words) * 0.35)

        stop_flag = threading.Event()

        def _ticker():
            if not words or not on_word_progress:
                return
            step_delay = duration / len(words)
            for idx in range(len(words)):
                if stop_flag.is_set():
                    break
                on_word_progress(idx)
                time.sleep(step_delay)

        t = threading.Thread(target=_ticker, daemon=True)
        t.start()
        winsound.PlaySound(str(wav_path), winsound.SND_FILENAME)
        stop_flag.set()

    def speak_wake_greeting(self, lang: str = "en", on_speech_start=None, on_word_progress=None):
        msg = "Boliye sir, kya help kar sakti hoon?" if lang == "hi" else "Hello sir, how can I help you?"
        if on_speech_start:
            on_speech_start(msg)

        if self.use_custom_voice:
            cache_file = self.wake_hi_cache if lang == "hi" else self.wake_en_cache
            if os.path.exists(cache_file):
                self._play_wav_with_word_sync(str(cache_file), msg, on_word_progress)
                return

        self._speak_system_tts(msg, on_word_progress)

    def speak_text(self, text: str, lang: str = None, on_speech_start=None, on_word_progress=None):
        if not text:
            return

        if on_speech_start:
            on_speech_start(text)

        target_lang = lang or self._detect_language(text)

        if self.use_custom_voice and self.tts_model and os.path.exists(MY_VOICE_WAV):
            try:
                temp_out = VOICE_CACHE_DIR / "last_reply.wav"
                self.tts_model.tts_to_file(
                    text=text,
                    speaker_wav=str(MY_VOICE_WAV),
                    language=target_lang,
                    file_path=str(temp_out)
                )
                self._play_wav_with_word_sync(str(temp_out), text, on_word_progress)
                return
            except Exception as e:
                print(f"[XTTS Speak Error] {e}")

        self._speak_system_tts(text, on_word_progress)

    def _speak_system_tts(self, text: str, on_word_progress=None):
        words = text.split()
        self._stop_requested = False
        try:
            engine = pyttsx3.init("sapi5")
            self._current_engine = engine
            voices = engine.getProperty("voices")
            if len(voices) > 1:
                engine.setProperty("voice", voices[1].id)
            engine.setProperty("rate", 180)

            # Character offset se word index map banana
            word_spans = []
            cursor = 0
            for idx, w in enumerate(words):
                start = text.find(w, cursor)
                if start == -1:
                    start = cursor
                word_spans.append((start, idx))
                cursor = start + len(w)

            def on_word(name, location, length):
                if self._stop_requested:
                    try:
                        engine.stop()
                    except Exception:
                        pass
                    return
                if on_word_progress and word_spans:
                    matched_idx = 0
                    for start_pos, idx in word_spans:
                        if location >= start_pos:
                            matched_idx = idx
                        else:
                            break
                    on_word_progress(matched_idx)

            if on_word_progress:
                engine.connect("started-word", on_word)

            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as e:
            print(f"[Default TTS Error] {e}")
        finally:
            self._current_engine = None