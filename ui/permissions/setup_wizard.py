from PySide6.QtWidgets import (QWizard, QWizardPage, QLabel, QVBoxLayout, 
                               QPushButton, QMessageBox, QProgressBar, QHBoxLayout, QWidget)
from PySide6.QtCore import Qt, QTimer, Signal, QThread
from PySide6.QtGui import QPalette, QColor, QIcon
from security.permissions.audio_check import check_microphone_permissions
from config import settings
import json
import os
import numpy as np
import sounddevice as sd

class SetupWizard(QWizard):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Gourity Initial Security Setup")
        self.resize(700, 500)
        
        # Use ClassicStyle to avoid hardcoded white page background on Windows
        self.setWizardStyle(QWizard.ClassicStyle)
        
        icon_path = os.path.join(settings.BASE_DIR, "ui", "assets", "logo.ico")
        self.setWindowIcon(QIcon(icon_path))
        
        # Force a dark palette
        palette = QPalette()
        dark_bg = QColor("#1e1e24")
        dark_text = QColor("#ffffff")
        palette.setColor(QPalette.Window, dark_bg)
        palette.setColor(QPalette.WindowText, dark_text)
        palette.setColor(QPalette.Base, dark_bg)
        palette.setColor(QPalette.AlternateBase, dark_bg)
        palette.setColor(QPalette.ToolTipBase, dark_text)
        palette.setColor(QPalette.ToolTipText, dark_text)
        palette.setColor(QPalette.Text, dark_text)
        palette.setColor(QPalette.Button, QColor("#3d3d40"))
        palette.setColor(QPalette.ButtonText, dark_text)
        self.setPalette(palette)
        
        # Load state to conditionally add pages
        state = settings.get_setup_state()
        
        self.addPage(WelcomePage())
        
        if not state.get("microphone_tested", False):
            self.addPage(MicrophonePermissionPage())
            self.addPage(SaySomethingPage())
            
        if not state.get("file_access_configured", False):
            self.addPage(PlaceholderConfigPage("File Access Configuration"))
            
        self.addPage(ValidationPage())
        
        self.setStyleSheet("""
            QWizard, QWizardPage, QWidget {
                background-color: #1e1e24;
                color: #ffffff;
            }
            QLabel {
                color: #ffffff;
                font-size: 16px;
                background: transparent;
            }
            QPushButton {
                background-color: #3d3d40;
                color: white;
                padding: 10px;
                border-radius: 5px;
                font-weight: bold;
                border: 1px solid #5d5d60;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #4d4d50;
            }
            QProgressBar {
                border: 1px solid #5d5d60;
                border-radius: 5px;
                background-color: #2d2d30;
                text-align: center;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
                width: 10px;
                margin: 0.5px;
            }
        """)

    def accept(self):
        config_file = os.path.join(settings.BASE_DIR, "config", "setup_state.json")
        try:
            with open(config_file, "w") as f:
                json.dump({"setup_completed": True}, f)
        except Exception as e:
            print(f"Error saving config: {e}")
        super().accept()

class WelcomePage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Welcome to Gourity")
        layout = QVBoxLayout(self)
        label = QLabel("Welcome to Gourity Assistant.\n\nTo ensure your privacy and security, Gourity does NOT silently grant broad permissions. You must complete this setup wizard to grant explicit access to your system.")
        label.setWordWrap(True)
        layout.addWidget(label)

class MicrophonePermissionPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Microphone Permission")
        self.layout = QVBoxLayout(self)
        
        self.label = QLabel("Gourity requires microphone access to hear your commands and detect the wake word.\n\nPlease allow microphone access to continue.")
        self.label.setWordWrap(True)
        self.layout.addWidget(self.label)
        
        self.allow_btn = QPushButton("Allow Microphone")
        self.allow_btn.clicked.connect(self.request_permission)
        self.layout.addWidget(self.allow_btn)
        
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #f44336; font-size: 14px;")
        self.error_label.setWordWrap(True)
        self.layout.addWidget(self.error_label)
        
        self.passed = False
        
    def request_permission(self):
        self.error_label.setText("Checking permissions...")
        import time
        # Force UI update
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()
        
        if check_microphone_permissions():
            self.allow_btn.setText("Allowed \u2713")
            self.allow_btn.setStyleSheet("background-color: #4CAF50; color: white;")
            self.allow_btn.setEnabled(False)
            self.error_label.setText("")
            self.passed = True
            
            # Save state
            settings.update_setup_state("microphone_allowed", True)
            
            self.completeChanged.emit()
        else:
            self.error_label.setText("Error: Microphone access denied or no device found.\n\nFix: Open Windows Settings -> Privacy & security -> Microphone. Enable 'Microphone access' and 'Let desktop apps access your microphone'.")
            
    def isComplete(self):
        return self.passed

class VolumeWorker(QThread):
    volume_update = Signal(int)
    success = Signal()
    error = Signal(str)
    
    def __init__(self):
        super().__init__()
        self.is_running = True
        self.success_frames = 0

        
    def callback(self, indata, frames, time, status):
        if not self.is_running:
            return
        # Calculate volume
        volume_norm = np.linalg.norm(indata) * 10
        vol_percent = min(100, int(volume_norm))
        self.volume_update.emit(vol_percent)
        
        if vol_percent > 15:
            self.success_frames += 1
            if self.success_frames > 5:
                self.success.emit()
                self.is_running = False
                
    def run(self):
        try:
            # Fix for Windows MME Error 1: Try to force WASAPI
            import sys
            if sys.platform == 'win32':
                for hostapi in sd.query_hostapis():
                    if 'WASAPI' in hostapi['name']:
                        # Set the default input device to the WASAPI default input device
                        sd.default.device = (hostapi['default_input_device'], sd.default.device[1])
                        break
                        
            # Let sounddevice choose the best default settings for the system to avoid MME errors
            with sd.InputStream(callback=self.callback):
                while self.is_running:
                    sd.sleep(100)
        except Exception as e:
            print(f"Visualizer stream error: {e}")
            self.error.emit(str(e))
            
    def stop(self):
        self.is_running = False
        self.quit()
        self.wait()

class SaySomethingPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Say Something")
        self.layout = QVBoxLayout(self)
        
        self.label = QLabel("Great! Now say something to verify your microphone is capturing audio.")
        self.label.setWordWrap(True)
        self.layout.addWidget(self.label)
        
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.layout.addWidget(self.progress)
        
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #4CAF50; font-weight: bold; font-size: 18px;")
        self.layout.addWidget(self.status_label)
        
        self.passed = False
        self.worker = None
        
    def initializePage(self):
        self.passed = False
        self.completeChanged.emit()
        self.status_label.setText("Listening...")
        self.status_label.setStyleSheet("color: #87cefa; font-weight: bold; font-size: 18px;")
        
        self.worker = VolumeWorker()
        self.worker.volume_update.connect(self.progress.setValue)
        self.worker.success.connect(self.on_success)
        self.worker.error.connect(self.on_error)
        self.worker.start()
        
    def on_error(self, error_msg):
        self.status_label.setText("Error capturing audio. Check privacy settings.")
        self.status_label.setStyleSheet("color: #f44336; font-weight: bold; font-size: 16px;")
        
    def on_success(self):
        self.status_label.setText("Success! Audio captured clearly.")
        self.status_label.setStyleSheet("color: #4CAF50; font-weight: bold; font-size: 18px;")
        self.progress.setValue(100)
        self.passed = True
        
        # Save state
        settings.update_setup_state("microphone_tested", True)
        
        self.completeChanged.emit()
        
    def cleanupPage(self):
        if self.worker:
            self.worker.stop()
            
    def isComplete(self):
        return self.passed

class PlaceholderConfigPage(QWizardPage):
    def __init__(self, title):
        super().__init__()
        self.setTitle(title)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Configure {title}.\n\nThis security setting will be implemented in a future phase."))

class ValidationPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Validation & Ready")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("All tests passed and permissions recorded.\n\nClick Finish to complete the setup and start Gourity in IDLE mode."))
