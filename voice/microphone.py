import sounddevice as sd
import queue
from core.logger import setup_logger

logger = setup_logger("gourity.voice.microphone")

class MicrophoneStream:
    def __init__(self, sample_rate=16000, channels=1, dtype='int16'):
        self.sample_rate = sample_rate
        self.channels = channels
        self.dtype = dtype
        self.queue = queue.Queue()
        self.stream = None
        self.is_recording = False
        
        # Fix for Windows MME Error 1
        import sys
        if sys.platform == 'win32':
            for hostapi in sd.query_hostapis():
                if 'WASAPI' in hostapi['name']:
                    # Set the default input device to the WASAPI default input device
                    sd.default.device = (hostapi['default_input_device'], sd.default.device[1])
                    break

    def callback(self, indata, frames, time, status):
        if status:
            logger.warning(f"Audio status: {status}")
        self.queue.put(bytes(indata))

    def start(self):
        logger.info("Starting audio stream...")
        self.stream = sd.RawInputStream(
            samplerate=self.sample_rate,
            blocksize=8000, # 0.5s chunks
            channels=self.channels,
            dtype=self.dtype,
            callback=self.callback
        )
        self.stream.start()

    def stop(self):
        logger.info("Stopping audio stream...")
        if self.stream:
            self.stream.stop()
            self.stream.close()

    def read_chunk(self) -> bytes:
        return self.queue.get()
