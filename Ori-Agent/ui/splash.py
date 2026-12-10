from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QProgressBar, QFrame, QGraphicsDropShadowEffect
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QFont
from ui.theme_and_logo import get_theme_palette, create_ori_logo_pixmap
from ui.dashboard import OriMainWindow


class OriSplashScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(480, 310)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.palette = get_theme_palette("auto")
        self.counter = 0
        self.init_ui()

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_progress)
        self.timer.start(14)

    def init_ui(self):
        p = self.palette
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)

        self.container = QFrame()
        self.container.setStyleSheet(f"""
            QFrame {{
                background-color: {p['bg_card']};
                border-radius: 22px;
                border: 2px solid {p['accent']};
            }}
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(25)
        shadow.setColor(QColor(234, 179, 8, 90))
        shadow.setOffset(0, 0)
        self.container.setGraphicsEffect(shadow)

        c_layout = QVBoxLayout(self.container)
        c_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c_layout.setSpacing(10)

        logo_lbl = QLabel()
        logo_lbl.setPixmap(create_ori_logo_pixmap(64))
        logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_lbl.setStyleSheet("border: none; background: transparent;")

        title = QLabel("O R I")
        title.setFont(QFont("Segoe UI", 34, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {p['text_primary']}; border: none; letter-spacing: 8px;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("PERSONAL DESKTOP AI AGENT")
        subtitle.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        subtitle.setStyleSheet(f"color: {p['accent']}; border: none; letter-spacing: 3px;")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.progress = QProgressBar()
        self.progress.setFixedSize(320, 6)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet(f"""
            QProgressBar {{ background-color: {p['bg_sub']}; border-radius: 3px; border: none; }}
            QProgressBar::chunk {{ background-color: {p['accent']}; border-radius: 3px; }}
        """)

        c_layout.addWidget(logo_lbl)
        c_layout.addWidget(title)
        c_layout.addWidget(subtitle)
        c_layout.addSpacing(10)
        c_layout.addWidget(self.progress, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.container)

    def update_progress(self):
        self.counter += 3
        self.progress.setValue(min(self.counter, 100))
        if self.counter >= 100:
            self.timer.stop()
            self.main_win = OriMainWindow()
            self.main_win.show()
            self.close()