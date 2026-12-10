import numpy as np
from core.logger import setup_logger

logger = setup_logger("gourity.voice.vad")

class EnergyVAD:
    def __init__(self, energy_threshold=500, silence_duration=1.0, sample_rate=16000):
        self.energy_threshold = energy_threshold
        self.silence_duration = silence_duration
        self.sample_rate = sample_rate
        self.silence_frames = 0
        self.is_speaking = False
        self.buffer = []
        # Calculate how many chunks of 0.5s (8000 frames) make up the silence duration
        # If blocksize is 8000, then 1 block is 0.5s.
        self.max_silence_blocks = int((silence_duration * sample_rate) / 8000)
        
    def process_chunk(self, raw_audio: bytes) -> bytes | None:
        """
        Process an audio chunk.
        Returns the full utterance (bytes) if speech has ended, else None.
        """
        audio_data = np.frombuffer(raw_audio, dtype=np.int16)
        
        # Calculate RMS energy
        energy = np.sqrt(np.mean(audio_data.astype(np.float32)**2))
        
        if energy > self.energy_threshold:
            if not self.is_speaking:
                logger.debug("Speech started.")
                self.is_speaking = True
            self.silence_frames = 0
            self.buffer.append(raw_audio)
        else:
            if self.is_speaking:
                self.buffer.append(raw_audio)
                self.silence_frames += 1
                if self.silence_frames >= self.max_silence_blocks:
                    logger.debug("Speech ended.")
                    self.is_speaking = False
                    self.silence_frames = 0
                    utterance = b"".join(self.buffer)
                    self.buffer = []
                    return utterance
            else:
                # Keep a small rolling buffer so we don't cut off the start
                self.buffer = [raw_audio]
                
        return None
