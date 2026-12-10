import math
import html
from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QGraphicsDropShadowEffect
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QRect, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QBrush
from ui.theme_and_logo import get_theme_palette, create_ori_logo_pixmap


class VoiceWaveWidget(QWidget):
    """Animated 7-Bar Audio Equalizer for Listening, Thinking & Speaking states"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(64, 36)
        self.phase = 0.0
        self.voice_level = 0.15
        self.state = "LISTENING"  # LISTENING | THINKING | SPEAKING

        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self._tick)
        self.anim_timer.start(45)

    def set_state(self, state: str):
        self.state = state

    def set_level(self, vol_0_to_100: int):
        # Smooth interpolation for fluid bar bounce
        target = max(0.12, min(vol_0_to_100 / 75.0, 1.0))
        self.voice_level = (self.voice_level * 0.5) + (target * 0.5)

    def _tick(self):
        self.phase += 0.35 if self.state == "THINKING" else 0.25
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bar_count = 7
        bar_width = 4
        gap = 4
        total_w = bar_count * bar_width + (bar_count - 1) * gap
        start_x = (self.width() - total_w) // 2
        center_y = self.height() / 2.0

        if self.state == "VISION":
            bar_color = QColor("#A855F7")   # Purple wave while analyzing screen
        elif self.state == "THINKING":
            bar_color = QColor("#38BDF8")   # Cyan wave while thinking
        elif self.state == "SPEAKING":
            bar_color = QColor("#4ADE80")   # Emerald green while Ori speaks
        else:
            bar_color = QColor("#FACC15")   # Amber Gold while listening to user

        painter.setBrush(QBrush(bar_color))
        painter.setPen(Qt.PenStyle.NoPen)

        for i in range(bar_count):
            wave = abs(math.sin(self.phase + i * 0.65))
            if self.state == "LISTENING":
                amp = max(0.18, wave * self.voice_level)
            elif self.state in ["THINKING", "VISION"]:
                amp = 0.25 + 0.65 * wave
            else:
                amp = 0.25 + 0.75 * abs(math.sin(self.phase * 1.4 + i * 0.8))

            bar_h = max(6, int(amp * (self.height() - 6)))
            x = start_x + i * (bar_width + gap)
            y = int(center_y - bar_h / 2.0)
            painter.drawRoundedRect(x, y, bar_width, bar_h, 2, 2)


class OriWakeUpOverlay(QWidget):
    terminate_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.pill_width = 620
        self.base_height = 115
        self.setFixedWidth(self.pill_width)
        self.setMinimumHeight(self.base_height)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.pulse_state = False
        self.palette = get_theme_palette("auto")

        self.spoken_words = []
        self.current_word_idx = -1

        self.init_ui()

        self.pulse_timer = QTimer(self)
        self.pulse_timer.timeout.connect(self.animate_pulse)

        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.hide_overlay)

    def init_ui(self):
        p = self.palette
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        self.pill = QFrame()
        self.pill.setStyleSheet(f"""
            QFrame {{
                background-color: {p['pill_bg']};
                border-radius: 32px;
                border: 2px solid {p['accent']};
            }}
        """)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setColor(QColor(234, 179, 8, 160))
        shadow.setOffset(0, 0)
        self.pill.setGraphicsEffect(shadow)

        row = QHBoxLayout(self.pill)
        row.setContentsMargins(18, 14, 22, 14)
        row.setSpacing(14)

        logo_lbl = QLabel()
        logo_lbl.setPixmap(create_ori_logo_pixmap(46))
        logo_lbl.setStyleSheet("border: none; background: transparent;")
        logo_lbl.setAlignment(Qt.AlignmentFlag.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(6)

        title_row = QHBoxLayout()
        self.title_lbl = QLabel("Ori Active — Listening...")
        self.title_lbl.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.title_lbl.setStyleSheet(f"color: {p['accent']}; border: none; background: transparent;")

        self.exec_time_lbl = QLabel("")
        self.exec_time_lbl.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        self.exec_time_lbl.setStyleSheet(f"color: {p['text_secondary']}; border: none; background: transparent;")

        self.terminate_btn = QPushButton("✕ Stop [Esc×2]")
        self.terminate_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.terminate_btn.setToolTip("Terminate working process and close/standby Ori (or tap Esc twice)")
        self.terminate_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(239, 68, 68, 0.16);
                color: #EF4444;
                border: 1px solid rgba(239, 68, 68, 0.55);
                border-radius: 11px;
                font-family: 'Segoe UI';
                font-size: 10px;
                font-weight: 700;
                padding: 3px 8px;
            }
            QPushButton:hover {
                background-color: #EF4444;
                color: #FFFFFF;
                border: 1px solid #DC2626;
            }
        """)
        self.terminate_btn.clicked.connect(self.terminate_requested.emit)

        title_row.addWidget(self.title_lbl)
        title_row.addStretch()
        title_row.addWidget(self.exec_time_lbl)
        title_row.addWidget(self.terminate_btn)

        self.sub_lbl = QLabel('Speak now (Say "Close Ori" to sleep)')
        self.sub_lbl.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
        self.sub_lbl.setWordWrap(True)
        self.sub_lbl.setTextFormat(Qt.TextFormat.RichText)
        self.sub_lbl.setStyleSheet(f"color: {p['text_primary']}; border: none; background: transparent;")

        text_col.addLayout(title_row)
        text_col.addWidget(self.sub_lbl)

        self.wave_widget = VoiceWaveWidget()

        row.addWidget(logo_lbl)
        row.addLayout(text_col, stretch=1)
        row.addWidget(self.wave_widget, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.pill)

    def update_live_volume(self, vol: int):
        if self.isVisible():
            self.wave_widget.set_level(vol)

    def _reposition_bottom_center(self, animate=False):
        self.adjustSize()
        screen = QApplication.primaryScreen().availableGeometry()
        target_x = (screen.width() - self.width()) // 2
        target_y = screen.height() - self.height() - 42

        if animate and not self.isVisible():
            self.setGeometry(target_x, target_y + 25, self.width(), self.height())
            self.show()
            self.raise_()
            self.anim = QPropertyAnimation(self, b"geometry")
            self.anim.setDuration(220)
            self.anim.setStartValue(QRect(target_x, target_y + 25, self.width(), self.height()))
            self.anim.setEndValue(QRect(target_x, target_y, self.width(), self.height()))
            self.anim.start()
        else:
            self.setGeometry(target_x, target_y, self.width(), self.height())
            if not self.isVisible():
                self.show()
            self.raise_()

    def show_listening(self, status_title="Ori Active — Listening...", sub_text='Speak now (Say "Close Ori" to sleep)'):
        self.palette = get_theme_palette("auto")
        self.hide_timer.stop()
        self.spoken_words = []
        self.current_word_idx = -1

        if "Working" in sub_text or "Working" in status_title:
            self.wave_widget.set_state("THINKING")
        elif "Viewing" in status_title or "Screen" in status_title:
            self.wave_widget.set_state("VISION")
        elif "Thinking" in status_title:
            self.wave_widget.set_state("THINKING")
        else:
            self.wave_widget.set_state("LISTENING")

        p = self.palette
        if status_title.startswith('"'):
            title_color = p['text_primary']
        elif ("Viewing" in status_title or "Screen" in status_title):
            title_color = "#C084FC"
        else:
            title_color = p['accent']

        self.title_lbl.setText(status_title)
        self.title_lbl.setStyleSheet(f"color: {title_color}; border: none; background: transparent;")
        self.terminate_btn.show()

        if "Working" in sub_text:
            sub_formatted = f"<span style='color: #38BDF8; font-weight: 700;'>● {html.escape(sub_text)}</span>"
        else:
            sub_formatted = f"<span style='color:{p['text_primary']};'>{html.escape(sub_text)}</span>"
        self.sub_lbl.setText(sub_formatted)

        was_hidden = not self.isVisible()
        self._reposition_bottom_center(animate=was_hidden)

        if not self.pulse_timer.isActive():
            self.pulse_timer.start(320)

    def set_exec_time(self, duration_sec: float):
        self.exec_time_lbl.setText(f"⚡ {duration_sec:.2f}s")

    def start_speaking_text(self, full_text: str):
        self.palette = get_theme_palette("auto")
        self.hide_timer.stop()
        self.spoken_words = full_text.split()
        self.current_word_idx = -1
        self.wave_widget.set_state("SPEAKING")

        p = self.palette
        self.title_lbl.setText("Ori Speaking...")
        self.title_lbl.setStyleSheet(f"color: {p['success_fg']}; border: none; background: transparent;")
        self.terminate_btn.show()
        self._render_highlighted_words()
        self._reposition_bottom_center(animate=not self.isVisible())

    def update_word_progress(self, word_idx: int):
        if not self.spoken_words:
            return
        self.current_word_idx = max(0, min(word_idx, len(self.spoken_words) - 1))
        self._render_highlighted_words()

    def _render_highlighted_words(self):
        p = self.palette
        active_color = "#FACC15" if p["is_dark"] else "#D97706"
        done_color = p["text_primary"]
        upcoming_color = p["text_secondary"]

        html_parts = []
        for idx, word in enumerate(self.spoken_words):
            safe_w = html.escape(word)
            if idx == self.current_word_idx:
                html_parts.append(
                    f"<span style='color:{active_color}; font-weight:800; text-decoration:underline;'>{safe_w}</span>"
                )
            elif idx < self.current_word_idx:
                html_parts.append(f"<span style='color:{done_color}; font-weight:600;'>{safe_w}</span>")
            else:
                html_parts.append(f"<span style='color:{upcoming_color};'>{safe_w}</span>")

        self.sub_lbl.setText(" ".join(html_parts))

    def show_closing(self, msg="Goodbye sir — Going to Standby"):
        p = self.palette
        self.terminate_btn.hide()
        self.title_lbl.setText("Ori Standby")
        self.title_lbl.setStyleSheet(f"color: {p['text_secondary']}; border: none; background: transparent;")
        self.sub_lbl.setText(f"<span style='color:{p['text_primary']};'>{html.escape(msg)}</span>")
        self._reposition_bottom_center(animate=False)
        self.hide_timer.start(1800)

    def animate_pulse(self):
        self.pulse_state = not self.pulse_state
        p = self.palette
        border_col = p['success_fg'] if self.pulse_state else p['accent']
        self.pill.setStyleSheet(f"""
            QFrame {{
                background-color: {p['pill_bg']};
                border-radius: 32px;
                border: 2px solid {border_col};
            }}
        """)

    def hide_overlay(self):
        self.pulse_timer.stop()
        self.hide()