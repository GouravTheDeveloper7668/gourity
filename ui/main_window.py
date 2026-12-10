from PySide6.QtWidgets import (
    QMainWindow,
    QLabel,
    QVBoxLayout,
    QWidget,
    QTextEdit,
    QHBoxLayout,
    QFrame,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GOURITY")
        self.resize(1200, 760)
        self.setMinimumSize(1000, 680)

        # Light SaaS-like shell with dark-left area and soft blue wave styling.
        self.setStyleSheet(
            """
            QMainWindow {
                background: #dceaff;
            }
            QWidget {
                color: #12203a;
            }
            QLabel {
                color: #233d59;
            }
            QFrame {
                border: none;
            }
            """
        )

        root = QWidget(self)
        root.setObjectName("appShell")
        root.setStyleSheet(
            """
            QWidget#appShell {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #eefaff, stop:1 #cbdcf6);
                border-radius: 18px;
            }
            """
        )

        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Top title bar.
        self.top_bar = QFrame()
        self.top_bar.setObjectName("topBar")
        self.top_bar.setFixedHeight(56)
        self.top_bar.setStyleSheet(
            """
            QFrame#topBar {
                background: #fdfefe;
                border-bottom: 1px solid #c8d9ee;
            }
            """
        )
        top_layout = QHBoxLayout(self.top_bar)
        top_layout.setContentsMargins(16, 8, 16, 8)

        self.brand = QLabel("GOURITY")
        self.brand.setFont(QFont("Arial", 17, QFont.Bold))
        self.brand.setStyleSheet("color: #233d59;")
        self.brand.setAlignment(Qt.AlignLeft)

        title_icon = QLabel("◔")
        title_icon.setStyleSheet("color: #39bdf2; font-size: 26px;")

        top_layout.addWidget(title_icon)
        top_layout.addWidget(self.brand)
        top_layout.addStretch()

        window_controls = QHBoxLayout()
        window_controls.setContentsMargins(0, 0, 0, 0)
        window_controls.setSpacing(8)
        # Keep controls visual-only; they match screenshot direction.
        self.min_btn = QLabel("−")
        self.min_btn.setStyleSheet("color: #576d88; font-size: 20px;")
        self.max_btn = QLabel("□")
        self.max_btn.setStyleSheet("color: #576d88; font-size: 18px;")
        self.close_btn = QLabel("×")
        self.close_btn.setStyleSheet("color: #576d88; font-size: 24px;")
        window_controls.addWidget(self.min_btn)
        window_controls.addWidget(self.max_btn)
        window_controls.addWidget(self.close_btn)
        top_layout.addLayout(window_controls)

        # Main app body layout with sidebar and content area.
        content_area = QWidget()
        content_area.setObjectName("contentArea")
        content_area.setStyleSheet(
            """
            QWidget#contentArea {
                background: #eef8ff;
            }
            """
        )

        body_layout = QHBoxLayout(content_area)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # Sidebar.
        self.side_bar = QFrame()
        self.side_bar.setObjectName("sideBar")
        self.side_bar.setMinimumWidth(190)
        self.side_bar.setStyleSheet(
            """
            QFrame#sideBar {
                background: #eef6ff;
                border-right: 1px solid #ccd9ee;
            }
            """
        )
        side_layout = QVBoxLayout(self.side_bar)
        side_layout.setContentsMargins(16, 20, 16, 20)
        side_layout.setSpacing(10)

        # Sidebar nav items.
        self.home_nav = QLabel("⌂ Home")
        self.home_nav.setObjectName("activeNav")
        self.home_nav.setStyleSheet(
            """
            QLabel#activeNav {
                color: #eefaff;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 #5fd8ff, stop:1 #6b89ff);
                border-radius: 10px;
                padding: 12px 14px;
                font-size: 15px;
                font-weight: 700;
            }
            """
        )
        self.settings_nav = QLabel("⚙ Settings")
        self.settings_nav.setStyleSheet("color: #2d516e; background: transparent; padding: 12px 14px; font-size: 14px; font-weight: 500;")
        self.about_nav = QLabel("ⓘ About")
        self.about_nav.setStyleSheet("color: #2d516e; background: transparent; padding: 12px 14px; font-size: 14px; font-weight: 500;")

        side_layout.addWidget(self.home_nav)
        side_layout.addWidget(self.settings_nav)
        side_layout.addWidget(self.about_nav)
        side_layout.addStretch()

        # Main visual page.
        self.main_body = QFrame()
        self.main_body.setObjectName("mainBody")
        self.main_body.setStyleSheet(
            """
            QFrame#mainBody {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #ffffff, stop:1 #eaf8ff);
            }
            """
        )
        self.content_panel = self.main_body
        body_center = QVBoxLayout(self.main_body)
        body_center.setContentsMargins(30, 35, 30, 30)
        body_center.setSpacing(20)

        # Centered logo area.
        logo_panel = QWidget()
        logo_panel.setStyleSheet("background: transparent;")
        logo_panel_layout = QVBoxLayout(logo_panel)
        logo_panel_layout.setContentsMargins(0, 0, 0, 0)

        # Circular logo mockup like screenshot.
        self.logo_circle = QLabel("G")
        self.logo_circle.setAlignment(Qt.AlignCenter)
        self.logo_circle.setStyleSheet(
            """
            QLabel {
                color: #eafaff;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #28c8ff, stop:1 #345dff);
                border-radius: 82px;
                border: 2px solid #c0eefb;
                font-size: 62px;
                font-weight: 800;
                min-height: 160px;
                min-width: 160px;
            }
            """
        )

        # UI text matching screenshot theme.
        self.app_title = QLabel("GOURITY")
        self.app_title.setAlignment(Qt.AlignCenter)
        self.app_title.setFont(QFont("Arial", 34, QFont.Bold))
        self.app_title.setStyleSheet("color: #1c355a; letter-spacing: 2px;")

        self.app_subtitle = QLabel("Gudiya — Personal AI Assistant")
        self.app_subtitle.setAlignment(Qt.AlignCenter)
        self.app_subtitle.setFont(QFont("Arial", 24))
        self.app_subtitle.setStyleSheet("color: #3f8eb9; padding: 8px;")

        self.app_desc = QLabel("Your private voice-first desktop assistant")
        self.app_desc.setAlignment(Qt.AlignCenter)
        self.app_desc.setStyleSheet("color: #536970; font-size: 17px; padding-top: 12px;")

        self.get_started = QLabel("→ Get Started")
        self.get_started.setObjectName("getStarted")
        self.get_started.setAlignment(Qt.AlignCenter)
        self.get_started.setStyleSheet(
            """
            QLabel#getStarted {
                color: #eefbff;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 #45d5ff, stop:1 #3158dd);
                border-radius: 20px;
                padding: 12px 30px;
                font-size: 16px;
                font-weight: 700;
            }
            """
        )

        self.security_line = QLabel("✓ Security & Privacy")
        self.security_line.setAlignment(Qt.AlignCenter)
        self.security_line.setStyleSheet("color: #2c6b9b; font-size: 14px; background: transparent; padding: 12px;")

        logo_panel_layout.addWidget(self.logo_circle, alignment=Qt.AlignCenter)
        logo_panel_layout.addWidget(self.app_title)
        logo_panel_layout.addWidget(self.app_subtitle)
        logo_panel_layout.addWidget(self.app_desc)
        logo_panel_layout.addWidget(self.get_started, alignment=Qt.AlignCenter)
        logo_panel_layout.addWidget(self.security_line)

        body_center.addWidget(logo_panel)
        body_layout.addWidget(self.side_bar)
        body_layout.addWidget(self.main_body)

        outer.addWidget(self.top_bar)
        outer.addWidget(content_area)
        self.setCentralWidget(root)

        # Keep existing field names for audio workflow and transcription updates.
        self.status_label = QLabel("Initializing...")
        self.status_label.setVisible(False)
        self.transcription_display = QTextEdit()
        self.transcription_display.setVisible(False)

    def update_status(self, text: str):
        self.status_label.setText(text)
        if "LISTENING" in text:
            self.status_label.setStyleSheet("color: #0f7d70; font-size: 16px; font-weight: bold;")
        else:
            self.status_label.setStyleSheet("color: #233d59; font-size: 16px; font-weight: bold;")

    def append_transcription(self, text: str):
        if self.transcription_display.isVisible():
            self.transcription_display.append(f"> {text}")
