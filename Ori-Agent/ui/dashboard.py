import os
import sounddevice as sd
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QProgressBar, QPushButton, QFrame,
    QDialog, QSystemTrayIcon, QMenu, QComboBox, QCheckBox,
    QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QAction

from config import MY_VOICE_WAV
from database.history_db import OriDatabase
from database.settings_manager import SettingsManager
from brain.intent_parser import IntentParser
from brain.voice_listener import OriVoiceEngineThread, GlobalEmergencyEscListener
from ui.wakeup_pill import OriWakeUpOverlay
from ui.theme_and_logo import get_theme_palette, create_ori_icon, create_ori_logo_pixmap


class MicPermissionDialog(QDialog):
    def __init__(self, palette: dict, parent=None):
        super().__init__(parent)
        self.setFixedSize(440, 250)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        layout = QVBoxLayout(self)
        container = QFrame()
        container.setStyleSheet(f"QFrame {{ background-color: {palette['bg_card']}; border-radius: 18px; border: 2px solid {palette['accent']}; }}")
        c_layout = QVBoxLayout(container)
        c_layout.setContentsMargins(25, 25, 25, 25)
        c_layout.setSpacing(14)

        icon_lbl = QLabel("Enable Ori Microphone Access")
        icon_lbl.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        icon_lbl.setStyleSheet(f"color: {palette['text_primary']}; border: none;")

        desc_lbl = QLabel("Grant one-time microphone permission so Ori can listen for wake words and execute tasks automatically.")
        desc_lbl.setWordWrap(True)
        desc_lbl.setFont(QFont("Segoe UI", 10))
        desc_lbl.setStyleSheet(f"color: {palette['text_secondary']}; border: none;")

        btn_layout = QHBoxLayout()
        deny_btn = QPushButton("Deny")
        deny_btn.setStyleSheet(f"QPushButton {{ background-color: {palette['bg_sub']}; color: {palette['text_primary']}; padding: 10px 18px; border-radius: 10px; font-weight: bold; border: none; }}")
        deny_btn.clicked.connect(self.reject)

        allow_btn = QPushButton("Allow & Save")
        allow_btn.setStyleSheet(f"QPushButton {{ background-color: {palette['accent']}; color: {palette['accent_text']}; padding: 10px 20px; border-radius: 10px; font-weight: bold; border: none; }}")
        allow_btn.clicked.connect(self.accept)

        btn_layout.addStretch()
        btn_layout.addWidget(deny_btn)
        btn_layout.addWidget(allow_btn)

        c_layout.addWidget(icon_lbl)
        c_layout.addWidget(desc_lbl)
        c_layout.addStretch()
        c_layout.addLayout(btn_layout)
        layout.addWidget(container)


class OriMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.voice_thread = None
        self.force_quit = False
        self.is_hard_muted = False

        self.settings = SettingsManager()
        self.db = OriDatabase()
        self.parser = IntentParser(self.db)

        saved_llm = self.settings.get("selected_llm_model")
        if saved_llm:
            self.parser.brain.set_model(saved_llm)

        self.permission_granted = bool(self.settings.get("mic_permission_granted"))
        self.theme_mode = self.settings.get("theme_mode") or "auto"
        self.palette = get_theme_palette(self.theme_mode)

        self.setWindowTitle("ORI — Personal Desktop AI Agent")
        self.setWindowIcon(create_ori_icon())
        self.resize(980, 720)

        self.wakeup_overlay = OriWakeUpOverlay()
        self.wakeup_overlay.terminate_requested.connect(self.on_emergency_terminate)

        # Global Emergency ESC listener (Double Esc press aborts working process and closes Ori)
        self.esc_listener = GlobalEmergencyEscListener(self)
        self.esc_listener.emergency_stop.connect(self.on_emergency_terminate)
        self.esc_listener.start()

        self.init_ui()
        self.apply_theme()
        self.populate_microphones()
        self.refresh_analytics_and_tables()
        self.setup_system_tray()

        if self.permission_granted:
            QTimer.singleShot(200, self.start_voice_engine)
        else:
            QTimer.singleShot(350, self.ask_mic_permission)

    def setup_system_tray(self):
        self.tray_icon = QSystemTrayIcon(create_ori_icon(), self)
        self.tray_icon.setToolTip("ORI Desktop AI Agent")

        tray_menu = QMenu()
        open_action = QAction("Open ORI Workspace", self)
        open_action.triggered.connect(self.show_dashboard)

        quit_action = QAction("Quit ORI Completely", self)
        quit_action.triggered.connect(self.quit_app)

        tray_menu.addAction(open_action)
        tray_menu.addSeparator()
        tray_menu.addAction(quit_action)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(lambda r: self.show_dashboard() if r == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.tray_icon.show()

    def show_dashboard(self):
        self.refresh_analytics_and_tables()
        self.showNormal()
        self.activateWindow()

    def init_ui(self):
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        main_layout = QVBoxLayout(self.central_widget)
        main_layout.setContentsMargins(28, 22, 28, 22)
        main_layout.setSpacing(16)

        # 1. TOP HEADER BAR
        header = QHBoxLayout()
        logo_lbl = QLabel()
        logo_lbl.setPixmap(create_ori_logo_pixmap(38))

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        self.brand_lbl = QLabel("ORI AI AGENT")
        self.brand_lbl.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        self.sub_brand_lbl = QLabel("Autonomous Local Desktop Assistant")
        self.sub_brand_lbl.setFont(QFont("Segoe UI", 9))
        title_col.addWidget(self.brand_lbl)
        title_col.addWidget(self.sub_brand_lbl)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Auto (System)", "Light (Beige)", "Dark (Charcoal)"])
        mode_idx = {"auto": 0, "light": 1, "dark": 2}.get(self.theme_mode, 0)
        self.theme_combo.setCurrentIndex(mode_idx)
        self.theme_combo.currentIndexChanged.connect(self.on_theme_changed)

        self.mute_btn = QPushButton("Mute Mic")
        self.mute_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mute_btn.clicked.connect(self.toggle_hard_mute)

        self.bg_btn = QPushButton("Run in Background")
        self.bg_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bg_btn.clicked.connect(self.close)

        self.status_badge = QLabel("● Sleep Mode (Muted)")

        header.addWidget(logo_lbl)
        header.addSpacing(10)
        header.addLayout(title_col)
        header.addStretch()
        header.addWidget(self.theme_combo)
        header.addSpacing(6)
        header.addWidget(self.mute_btn)
        header.addSpacing(6)
        header.addWidget(self.bg_btn)
        header.addSpacing(8)
        header.addWidget(self.status_badge)
        main_layout.addLayout(header)

        # 2. KPI ANALYTICS CARDS ROW
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)

        self.card_wake, self.val_wake = self._create_kpi_card("TOTAL WAKE-UPS", "0")
        self.card_tasks, self.val_tasks = self._create_kpi_card("TASKS ASSIGNED", "0")
        self.card_errors, self.val_errors = self._create_kpi_card("SYSTEM ISSUES / LOGS", "0")

        kpi_row.addWidget(self.card_wake)
        kpi_row.addWidget(self.card_tasks)
        kpi_row.addWidget(self.card_errors)
        main_layout.addLayout(kpi_row)

        # 3. TABBED WORKSPACE
        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(lambda _: self.refresh_analytics_and_tables())

        # --- TAB 1: LIVE CONTROL ---
        tab_live = QWidget()
        live_layout = QVBoxLayout(tab_live)
        live_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        live_layout.setSpacing(14)

        self.orb_lbl = QLabel()
        self.orb_lbl.setPixmap(create_ori_logo_pixmap(90))
        self.orb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.settings_card = QFrame()
        self.settings_card.setFixedWidth(560)
        s_layout = QVBoxLayout(self.settings_card)
        s_layout.setContentsMargins(18, 14, 18, 14)
        s_layout.setSpacing(10)

        mic_row = QHBoxLayout()
        self.mic_title = QLabel("Input Microphone:")
        self.mic_title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self.mic_combo = QComboBox()
        self.mic_combo.setFixedWidth(340)
        self.mic_combo.currentIndexChanged.connect(self.on_mic_changed)
        mic_row.addWidget(self.mic_title)
        mic_row.addStretch()
        mic_row.addWidget(self.mic_combo)

        voice_row = QHBoxLayout()
        self.voice_title = QLabel("Agent Voice Engine:")
        self.voice_title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self.voice_toggle = QCheckBox()
        self.voice_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        is_custom = bool(self.settings.get("use_custom_voice"))
        self.voice_toggle.setChecked(is_custom)
        self._update_toggle_label(is_custom)
        self.voice_toggle.toggled.connect(self.on_voice_mode_toggled)
        voice_row.addWidget(self.voice_title)
        voice_row.addStretch()
        voice_row.addWidget(self.voice_toggle)

        llm_row = QHBoxLayout()
        self.llm_title = QLabel("Chat AI Brain (Ollama):")
        self.llm_title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self.llm_combo = QComboBox()
        self.llm_combo.setFixedWidth(340)
        self.llm_combo.addItems(self.parser.brain.list_installed_models())
        self.llm_combo.setCurrentText(self.parser.brain.selected_model)
        self.llm_combo.currentTextChanged.connect(self.on_llm_changed)
        llm_row.addWidget(self.llm_title)
        llm_row.addStretch()
        llm_row.addWidget(self.llm_combo)

        vision_row = QHBoxLayout()
        self.vision_title = QLabel("Screen Vision Model:")
        self.vision_title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self.vision_badge = QLabel(f"● {self.parser.brain.vision_model} (Active)")
        self.vision_badge.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self.vision_badge.setStyleSheet("color: #A855F7; border: none;")
        vision_row.addWidget(self.vision_title)
        vision_row.addStretch()
        vision_row.addWidget(self.vision_badge)

        s_layout.addLayout(mic_row)
        s_layout.addLayout(voice_row)
        s_layout.addLayout(llm_row)
        s_layout.addLayout(vision_row)

        self.instruction_lbl = QLabel("Preparing Ori Engine...")
        self.instruction_lbl.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        self.instruction_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.volume_bar = QProgressBar()
        self.volume_bar.setFixedSize(460, 10)
        self.volume_bar.setRange(0, 100)
        self.volume_bar.setTextVisible(False)

        self.debug_heard_lbl = QLabel('Live Transcript: Sleep Mode (General talks & videos ignored)')
        self.debug_heard_lbl.setFont(QFont("Segoe UI", 10))

        self.action_status_lbl = QLabel("Last Action / Reply: Ready")
        self.action_status_lbl.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self.action_status_lbl.setWordWrap(True)
        self.action_status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        live_layout.addWidget(self.orb_lbl, alignment=Qt.AlignmentFlag.AlignCenter)
        live_layout.addWidget(self.settings_card, alignment=Qt.AlignmentFlag.AlignCenter)
        live_layout.addWidget(self.instruction_lbl, alignment=Qt.AlignmentFlag.AlignCenter)
        live_layout.addWidget(self.volume_bar, alignment=Qt.AlignmentFlag.AlignCenter)
        live_layout.addWidget(self.debug_heard_lbl, alignment=Qt.AlignmentFlag.AlignCenter)
        live_layout.addWidget(self.action_status_lbl, alignment=Qt.AlignmentFlag.AlignCenter)

        # --- TAB 2: TASK HISTORY TABLE ---
        tab_history = QWidget()
        hist_layout = QVBoxLayout(tab_history)
        self.history_table = QTableWidget(0, 4)
        self.history_table.setHorizontalHeaderLabels(["Timestamp", "Assigned Command", "Action / AI Response", "Status"])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.history_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.history_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        hist_layout.addWidget(self.history_table)

        # --- TAB 3: SYSTEM & ERROR LOGS TABLE ---
        tab_logs = QWidget()
        logs_layout = QVBoxLayout(tab_logs)
        self.logs_table = QTableWidget(0, 3)
        self.logs_table.setHorizontalHeaderLabels(["Timestamp", "Event Type", "System / Error Detail"])
        self.logs_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.logs_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.logs_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.logs_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        logs_layout.addWidget(self.logs_table)

        self.tabs.addTab(tab_live, "Live Agent Control")
        self.tabs.addTab(tab_history, "Task History")
        self.tabs.addTab(tab_logs, "System & Issue Logs")
        main_layout.addWidget(self.tabs)

    def _create_kpi_card(self, title: str, initial_val: str):
        card = QFrame()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(4)

        lbl_t = QLabel(title)
        lbl_t.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        lbl_t.setObjectName("kpi_title")

        lbl_v = QLabel(initial_val)
        lbl_v.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
        lbl_v.setObjectName("kpi_value")

        layout.addWidget(lbl_t)
        layout.addWidget(lbl_v)
        return card, lbl_v

    def apply_theme(self):
        p = self.palette
        self.setStyleSheet(f"QMainWindow, QWidget {{ background-color: {p['bg_main']}; color: {p['text_primary']}; }}")
        self.brand_lbl.setStyleSheet(f"color: {p['text_primary']}; letter-spacing: 2px;")
        self.sub_brand_lbl.setStyleSheet(f"color: {p['text_secondary']};")

        combo_style = f"""
            QComboBox {{
                background-color: {p['bg_card']}; color: {p['text_primary']};
                border: 1px solid {p['border']}; border-radius: 8px; padding: 6px 12px; font-weight: bold;
            }}
        """
        self.theme_combo.setStyleSheet(combo_style)
        self.mic_combo.setStyleSheet(combo_style)
        self.llm_combo.setStyleSheet(combo_style)

        self.mute_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {p['bg_sub']}; color: {p['text_primary']};
                border: 1px solid {p['border']}; border-radius: 8px; padding: 7px 14px; font-weight: bold;
            }}
        """)

        self.bg_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {p['accent']}; color: {p['accent_text']};
                border-radius: 8px; padding: 7px 15px; font-weight: bold;
            }}
            QPushButton:hover {{ background-color: {p['accent_hover']}; }}
        """)

        self.status_badge.setStyleSheet(f"""
            background-color: {p['bg_sub']}; color: {p['text_secondary']};
            padding: 7px 14px; border-radius: 10px; font-weight: bold; font-size: 12px;
        """)

        card_style = f"""
            QFrame {{
                background-color: {p['bg_card']}; border: 1px solid {p['border']}; border-radius: 12px;
            }}
            QLabel#kpi_title {{ color: {p['text_secondary']}; border: none; }}
            QLabel#kpi_value {{ color: {p['accent']}; border: none; }}
        """
        self.card_wake.setStyleSheet(card_style)
        self.card_tasks.setStyleSheet(card_style)
        self.card_errors.setStyleSheet(card_style)
        self.settings_card.setStyleSheet(f"QFrame {{ background-color: {p['bg_card']}; border: 1px solid {p['border']}; border-radius: 14px; }}")
        self.mic_title.setStyleSheet(f"color: {p['text_primary']}; border: none;")
        self.voice_title.setStyleSheet(f"color: {p['text_primary']}; border: none;")
        self.llm_title.setStyleSheet(f"color: {p['text_primary']}; border: none;")

        self.volume_bar.setStyleSheet(f"""
            QProgressBar {{ background-color: {p['bg_sub']}; border-radius: 5px; border: 1px solid {p['border']}; }}
            QProgressBar::chunk {{ background-color: {p['accent']}; border-radius: 4px; }}
        """)

        self.debug_heard_lbl.setStyleSheet(f"background-color: {p['bg_card']}; color: {p['text_secondary']}; border: 1px dashed {p['border']}; padding: 8px 18px; border-radius: 8px;")
        self.action_status_lbl.setStyleSheet(f"background-color: {p['bg_sub']}; color: {p['text_primary']}; padding: 9px 20px; border-radius: 8px;")

        self.tabs.setStyleSheet(f"""
            QTabWidget::pane {{ border: 1px solid {p['border']}; background-color: {p['bg_card']}; border-radius: 10px; }}
            QTabBar::tab {{ background-color: {p['bg_sub']}; color: {p['text_secondary']}; padding: 9px 20px; border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 4px; font-weight: bold; }}
            QTabBar::tab:selected {{ background-color: {p['accent']}; color: {p['accent_text']}; }}
        """)

        table_style = f"""
            QTableWidget {{ background-color: {p['bg_card']}; color: {p['text_primary']}; gridline-color: {p['border']}; border: none; }}
            QHeaderView::section {{ background-color: {p['bg_sub']}; color: {p['text_primary']}; padding: 8px; border: 1px solid {p['border']}; font-weight: bold; }}
        """
        self.history_table.setStyleSheet(table_style)
        self.logs_table.setStyleSheet(table_style)

    def toggle_hard_mute(self):
        self.is_hard_muted = not self.is_hard_muted
        self.mute_btn.setText("Unmute Mic" if self.is_hard_muted else "Mute Mic")
        if self.voice_thread and self.voice_thread.isRunning():
            self.voice_thread.set_manual_mute(self.is_hard_muted)
        if self.is_hard_muted:
            self.wakeup_overlay.hide_overlay()

    def on_sleep_state_changed(self, is_sleeping: bool):
        p = self.palette
        if self.is_hard_muted:
            self.status_badge.setText("● Mic Hard-Muted")
            self.status_badge.setStyleSheet(f"background-color: {p['error_bg']}; color: {p['error_fg']}; padding: 7px 14px; border-radius: 10px; font-weight: bold; font-size: 12px;")
        elif is_sleeping:
            self.status_badge.setText("● Sleep Mode (Videos/Talks Ignored)")
            self.status_badge.setStyleSheet(f"background-color: {p['bg_sub']}; color: {p['text_secondary']}; padding: 7px 14px; border-radius: 10px; font-weight: bold; font-size: 12px;")
            self.debug_heard_lbl.setText('Live Transcript: Sleep Mode (General talks & videos ignored)')
        else:
            self.status_badge.setText("● Awake & Listening")
            self.status_badge.setStyleSheet(f"background-color: {p['success_bg']}; color: {p['success_fg']}; padding: 7px 14px; border-radius: 10px; font-weight: bold; font-size: 12px;")

    def on_theme_changed(self, idx: int):
        mode = {0: "auto", 1: "light", 2: "dark"}.get(idx, "auto")
        self.theme_mode = mode
        self.settings.set("theme_mode", mode)
        self.palette = get_theme_palette(mode)
        self.apply_theme()

    def on_llm_changed(self, model_name: str):
        self.parser.brain.set_model(model_name)
        self.settings.set("selected_llm_model", model_name)
        self.db.log_event("INFO", f"Switched Ollama Chat Model to {model_name}")

    def refresh_analytics_and_tables(self):
        stats = self.db.get_stats()
        self.val_wake.setText(str(stats["wake_ups"]))
        self.val_tasks.setText(str(stats["tasks"]))
        self.val_errors.setText(str(stats["errors"]))

        tasks = self.db.get_recent_tasks(50)
        self.history_table.setRowCount(len(tasks))
        for r, row in enumerate(tasks):
            for c, val in enumerate(row):
                self.history_table.setItem(r, c, QTableWidgetItem(str(val)))

        logs = self.db.get_recent_logs(60)
        self.logs_table.setRowCount(len(logs))
        for r, row in enumerate(logs):
            for c, val in enumerate(row):
                self.logs_table.setItem(r, c, QTableWidgetItem(str(val)))

    def _update_toggle_label(self, is_custom: bool):
        if is_custom:
            has_wav = os.path.exists(MY_VOICE_WAV)
            suffix = "Cloned Active" if has_wav else "my_voice.wav missing"
            self.voice_toggle.setText(f"ON — My Custom Voice ({suffix})")
            self.voice_toggle.setStyleSheet("color: #D97706; font-weight: bold; border: none;")
        else:
            self.voice_toggle.setText("OFF — Default Voice (Zero Load)")
            self.voice_toggle.setStyleSheet("color: #65A30D; font-weight: bold; border: none;")

    def on_voice_mode_toggled(self, checked: bool):
        self._update_toggle_label(checked)
        self.settings.set("use_custom_voice", checked)
        if self.voice_thread and self.voice_thread.isRunning():
            self.voice_thread.set_custom_voice(checked)

    def populate_microphones(self):
        self.mic_combo.blockSignals(True)
        self.mic_combo.clear()
        devices = sd.query_devices()
        saved_mic = self.settings.get("selected_mic_index")
        default_in = saved_mic if saved_mic is not None else sd.default.device[0]
        selected_idx = 0

        for idx, dev in enumerate(devices):
            if dev['max_input_channels'] > 0:
                hostapi_name = sd.query_hostapis(dev['hostapi'])['name']
                if "MME" in hostapi_name or "WASAPI" in hostapi_name:
                    self.mic_combo.addItem(f"[{idx}] {dev['name']} ({hostapi_name})", idx)
                    if idx == default_in:
                        selected_idx = self.mic_combo.count() - 1

        self.mic_combo.setCurrentIndex(selected_idx)
        self.mic_combo.blockSignals(False)

    def on_mic_changed(self):
        dev_id = self.mic_combo.currentData()
        self.settings.set("selected_mic_index", dev_id)
        if self.permission_granted:
            self.start_voice_engine()

    def ask_mic_permission(self):
        dialog = MicPermissionDialog(self.palette, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.permission_granted = True
            self.settings.set("mic_permission_granted", True)
            self.settings.set("selected_mic_index", self.mic_combo.currentData())
            self.start_voice_engine()
        else:
            self.status_badge.setText("● Mic Denied")

    def start_voice_engine(self):
        if self.voice_thread and self.voice_thread.isRunning():
            self.voice_thread.stop()

        dev_id = self.mic_combo.currentData()
        use_custom = bool(self.settings.get("use_custom_voice"))

        self.voice_thread = OriVoiceEngineThread(
            self.parser,
            device_index=dev_id,
            use_custom_voice=use_custom
        )
        self.voice_thread.volume_updated.connect(self.volume_bar.setValue)
        self.voice_thread.status_update.connect(self.on_engine_status)
        self.voice_thread.heard_debug.connect(lambda txt: self.debug_heard_lbl.setText(f'Live Heard: "{txt}"'))
        self.voice_thread.wake_word_detected.connect(lambda _: self.refresh_analytics_and_tables())
        self.voice_thread.command_listening.connect(self.on_command_listening)
        self.voice_thread.command_executed.connect(self.on_command_done)
        self.voice_thread.session_closed.connect(self.on_session_closed)
        self.voice_thread.sleep_state_changed.connect(self.on_sleep_state_changed)
        self.voice_thread.error_occurred.connect(self.on_engine_error)
        self.voice_thread.speech_started.connect(self.wakeup_overlay.start_speaking_text)
        self.voice_thread.speech_word_progress.connect(self.wakeup_overlay.update_word_progress)
        self.voice_thread.volume_updated.connect(self.wakeup_overlay.update_live_volume)
        self.voice_thread.execution_timed.connect(self.wakeup_overlay.set_exec_time)
        self.voice_thread.start()

    def on_engine_status(self, msg):
        self.instruction_lbl.setText(msg)
        self.refresh_analytics_and_tables()

    def on_command_listening(self, title: str, sub: str):
        if sub and sub != 'Speak now (Say "Close Ori" to sleep)':
            self.instruction_lbl.setText(f"{title} — {sub}")
        else:
            self.instruction_lbl.setText(title)
        self.wakeup_overlay.show_listening(title, sub)

    def on_command_done(self, cmd_text: str, result_msg: str):
        self.action_status_lbl.setText(f"Ori: {result_msg}")
        self.refresh_analytics_and_tables()

    def on_session_closed(self, goodbye_msg: str):
        self.instruction_lbl.setText('Sleep Mode (AI Muted) — Say "Hey Ori" or "Suniye Ji" to wake')
        self.action_status_lbl.setText(f"Ori: {goodbye_msg}")
        self.wakeup_overlay.show_closing(goodbye_msg)
        self.refresh_analytics_and_tables()

    def on_emergency_terminate(self):
        print("[Emergency Terminate] Triggered by Double ESC or Stop button!")
        if self.voice_thread:
            self.voice_thread.terminate_active_task()
        self.wakeup_overlay.show_closing("Task Terminated — Ori in Standby")
        self.instruction_lbl.setText('Task Terminated — Say "Hey Ori" or "Suniye Ji" to wake')
        self.action_status_lbl.setText("Ori: Emergency Terminated")
        self.db.log_event("WARNING", "Task terminated via Double ESC or Stop button")
        self.refresh_analytics_and_tables()

    def on_engine_error(self, err):
        self.instruction_lbl.setText(f"Issue Logged: {err[:60]}")
        self.refresh_analytics_and_tables()

    def closeEvent(self, event):
        if not self.force_quit:
            event.ignore()
            self.hide()
            self.tray_icon.showMessage(
                "ORI is running in background",
                'Say "Hey Ori" or "Suniye Ji" anytime!',
                QSystemTrayIcon.MessageIcon.Information,
                2000
            )
        else:
            if hasattr(self, 'esc_listener') and self.esc_listener.isRunning():
                self.esc_listener.stop()
            if self.voice_thread and self.voice_thread.isRunning():
                self.voice_thread.stop()
            self.tray_icon.hide()
            event.accept()

    def quit_app(self):
        self.force_quit = True
        if hasattr(self, 'esc_listener') and self.esc_listener.isRunning():
            self.esc_listener.stop()
        self.close()