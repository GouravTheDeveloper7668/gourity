import speech_recognition as sr
from core.logger import setup_logger

logger = setup_logger("gourity.voice.stt")

class STTEngine:
    def __init__(self, sample_rate=16000):
        self.recognizer = sr.Recognizer()
        self.sample_rate = sample_rate

    def transcribe(self, raw_audio: bytes) -> str:
        """Transcribes raw PCM 16-bit audio bytes to text."""
        # Convert raw bytes to AudioData
        audio_data = sr.AudioData(raw_audio, self.sample_rate, 2) # 2 bytes per sample (int16)
        
        try:
            logger.info("Transcribing audio...")
            # Use Google Web Speech API for prototyping
            text = self.recognizer.recognize_google(audio_data)
            logger.info(f"Transcription: {text}")
            return text
        except sr.UnknownValueError:
            logger.debug("STT could not understand the audio")
            return ""
        except sr.RequestError as e:
            logger.error(f"Could not request results from Google Speech Recognition service; {e}")
            return ""
        except Exception as e:
            logger.error(f"STT Error: {e}")
            return ""
