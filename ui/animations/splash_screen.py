from PySide6.QtWidgets import QSplashScreen, QLabel
from PySide6.QtGui import QPixmap, QColor, QPainter, QFont
from PySide6.QtCore import Qt
import os
from config import settings


class AppSplashScreen(QSplashScreen):
    def __init__(self):
        # Load the generated logo
        icon_path = os.path.join(settings.BASE_DIR, "ui", "assets", "logo_dark.jpg")

        pixmap = QPixmap(icon_path)
        # Scale to a reasonable splash screen size, keeping aspect ratio
        pixmap = pixmap.scaled(460, 460, Qt.KeepAspectRatio, Qt.SmoothTransformation)

        super().__init__(pixmap)
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setObjectName("AppSplashScreen")

        # Create a screenshot-inspired light cloud-blue splash design.
        self.setStyleSheet(
            """
            QSplashScreen {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #eefaff, stop:1 #c8dffc);
                color: #233d59;
            }
            QLabel {
                color: #233d59;
            }
            """
        )

        self.status_label = QLabel("Initializing...", self)
        self.status_label.setObjectName("splashStatusLabel")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet(
            """
            QLabel#splashStatusLabel {
                color: #1e466a;
                background: transparent;
                font-size: 14px;
                font-weight: 700;
                padding: 5px 14px;
            }
            """
        )
        self.status_label.setGeometry(40, 365, 380, 40)

        # Keep the older showMessage feedback for compatibility with existing flow.
        self.showMessage("Initializing...", Qt.AlignBottom | Qt.AlignCenter, QColor("#1e466a"))

    def update_status(self, message: str):
        self.status_label.setText(message)
        self.showMessage(message, Qt.AlignBottom | Qt.AlignCenter, QColor("#1e466a"))
