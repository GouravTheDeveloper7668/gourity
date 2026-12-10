import os
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

import sys
from PyQt6.QtWidgets import QApplication
from ui.splash import OriSplashScreen


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    splash = OriSplashScreen()
    splash.show()
    sys.exit(app.exec())