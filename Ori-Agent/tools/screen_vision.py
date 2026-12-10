import io
import base64
from pathlib import Path
from PIL import Image, ImageGrab
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QBuffer, QIODevice, Qt
from config import VOICE_CACHE_DIR


class ScreenVision:
    def __init__(self):
        self.last_screenshot_path = VOICE_CACHE_DIR / "last_screen.jpg"

    def capture_screen_b64(self, max_width: int = 960, max_height: int = 540, quality: int = 65) -> str:
        """
        Captures the current screen and returns a base64 encoded JPEG string.
        Optimized for vision LLM inference speed by downscaling to 960x540.
        """
        # Method 1: PyQt6 Screen Capture (fastest & native to GUI)
        try:
            app = QApplication.instance()
            if app:
                screen = app.primaryScreen()
                if screen:
                    pixmap = screen.grabWindow(0)
                    scaled = pixmap.scaled(
                        max_width,
                        max_height,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation
                    )
                    buffer = QBuffer()
                    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
                    scaled.save(buffer, "JPEG", quality)
                    raw_bytes = bytes(buffer.data())
                    buffer.close()

                    # Save debug copy
                    try:
                        with open(self.last_screenshot_path, "wb") as f:
                            f.write(raw_bytes)
                    except Exception:
                        pass

                    return base64.b64encode(raw_bytes).decode("utf-8")
        except Exception:
            pass

        # Method 2: PIL.ImageGrab fallback
        try:
            img = ImageGrab.grab()
            img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality)
            raw_bytes = buf.getvalue()

            # Save debug copy
            try:
                with open(self.last_screenshot_path, "wb") as f:
                    f.write(raw_bytes)
            except Exception:
                pass

            return base64.b64encode(raw_bytes).decode("utf-8")
        except Exception as e:
            print(f"[ScreenVision] Screen capture error: {e}")
            return ""
