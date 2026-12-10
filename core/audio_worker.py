from PySide6.QtCore import QThread, Signal
from voice.microphone import MicrophoneStream
from voice.vad.detector import EnergyVAD
from voice.stt.engine import STTEngine
from core.logger import setup_logger
import speech_recognition as sr
import queue
import time

logger = setup_logger("gourity.core.audio_worker")

class AudioWorker(QThread):
    # Signals to communicate with the UI thread
    transcription_ready = Signal(str)
    status_changed = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.is_running = True
        self.microphone = MicrophoneStream()
        self.vad = EnergyVAD()
        self.stt = STTEngine()
        
        # We need a separate recognizer for offline Sphinx Wake Word
        self.ww_recognizer = sr.Recognizer()
        
        self.state = "IDLE" # States: IDLE, LISTENING
        self.idle_start_time = time.time()

    def run(self):
        logger.info("Audio worker thread started.")
        self.status_changed.emit("IDLE - Waiting for 'Hey Gudiya'")
        self.microphone.start()
        
        while self.is_running:
            try:
                # Get audio chunk from microphone (blocking with timeout)
                chunk = self.microphone.queue.get(timeout=1.0)
                
                # Pass chunk to VAD to get a full utterance
                utterance = self.vad.process_chunk(chunk)
                
                if utterance:
                    if self.state == "IDLE":
                        self.process_wake_word(utterance)
                    elif self.state == "LISTENING":
                        self.process_command(utterance)
                    
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Error in audio worker loop: {e}")
                
        self.microphone.stop()
        logger.info("Audio worker thread stopped.")
        
    def process_wake_word(self, utterance: bytes):
        """Offline keyword spotting to detect 'Hey Gudiya'"""
        audio_data = sr.AudioData(utterance, self.stt.sample_rate, 2)
        try:
            # Using Sphinx for offline, fast keyword spotting. 
            # 1.0 is the sensitivity multiplier.
            res = self.ww_recognizer.recognize_sphinx(
                audio_data, 
                keyword_entries=[("hey gudiya", 1.0)]
            )
            
            if "hey gudiya" in res.lower():
                logger.info("Wake word detected!")
                self.state = "LISTENING"
                self.status_changed.emit("WAKE WORD DETECTED - LISTENING...")
                
        except sr.UnknownValueError:
            pass # Normal, no wake word detected
        except Exception as e:
            logger.error(f"Wake word detection error: {e}")

    def process_command(self, utterance: bytes):
        """Online STT for the actual command after wake word"""
        self.status_changed.emit("Processing speech...")
        text = self.stt.transcribe(utterance)
        
        if text:
            self.transcription_ready.emit(text)
        else:
            # Handle false detection or noise by silently failing
            logger.debug("Empty transcription, returning to IDLE.")
            
        # Immediately return to IDLE after one command
        self.state = "IDLE"
        self.status_changed.emit("IDLE - Waiting for 'Hey Gudiya'")

    def stop(self):
        self.is_running = False
        self.quit()
        self.wait()
