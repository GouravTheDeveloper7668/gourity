import sounddevice as sd
from core.logger import setup_logger

logger = setup_logger("gourity.security.audio_check")

def check_microphone_permissions() -> bool:
    """
    Checks if a microphone is available and accessible by attempting to open a brief stream.
    Returns True if a microphone is successfully opened.
    """
    import sys
    if sys.platform == 'win32':
        for hostapi in sd.query_hostapis():
            if 'WASAPI' in hostapi['name']:
                # Set the default input device to the WASAPI default input device
                sd.default.device = (hostapi['default_input_device'], sd.default.device[1])
                break
                
    try:
        # Check if there are any input devices
        devices = sd.query_devices()
        input_devices = [d for d in devices if d['max_input_channels'] > 0]
        
        if not input_devices:
            logger.warning("No microphone devices found.")
            return False
            
        # Actually attempt to open a stream to trigger Windows Privacy check / Microphone indicator
        def dummy_callback(indata, frames, time, status):
            pass
            
        with sd.InputStream(callback=dummy_callback):
            sd.sleep(100) # Keep it open for 100ms just to verify
            
        logger.info("Microphone stream successfully opened. Access is granted.")
        return True
    except Exception as e:
        logger.error(f"Microphone access failed: {e}")
        return False
