import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

from core.logger import setup_logger
from ui.main_window import MainWindow
from ui.tray.system_tray import SystemTray
from ui.animations.splash_screen import AppSplashScreen
from ui.permissions.setup_wizard import SetupWizard
from security.permissions.audio_check import check_microphone_permissions
from core.audio_worker import AudioWorker
from config import settings

logger = setup_logger("gourity.app")

def main():
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    
    # Fix for Windows Taskbar Icon grouping and display
    if sys.platform == "win32":
        import ctypes
        myappid = 'gourity.ai.assistant.0.1' # arbitrary string
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        except Exception:
            pass

    app = QApplication(sys.argv)
    
    # Prevents app from quitting when the last window is closed
    app.setQuitOnLastWindowClosed(False)
    
    # Set global app icon
    import os
    from PySide6.QtGui import QIcon
    icon_path = os.path.join(settings.BASE_DIR, "ui", "assets", "logo_dark.jpg")
    app.setWindowIcon(QIcon(icon_path))
    
    # 1. Show Splash Screen
    splash = AppSplashScreen()
    splash.show()
    app.processEvents()
    
    # Check if first run
    if not settings.is_setup_completed():
        splash.update_status("First run detected. Preparing setup...")
        app.processEvents()
        QTimer.singleShot(1000, lambda: launch_setup(app, splash))
    else:
        # 2. Normal Startup Check
        splash.update_status("Checking microphone permissions...")
        app.processEvents()
        
        mic_ok = check_microphone_permissions()
        if mic_ok:
            splash.update_status("Microphone access granted.")
        else:
            splash.update_status("Warning: Microphone not accessible.")
            logger.warning("Starting without microphone access.")
        
        app.processEvents()
        
        # Simulate a small delay so user can read the splash status
        QTimer.singleShot(1500, lambda: finalize_startup(app, splash, mic_ok))
    
    sys.exit(app.exec())

def launch_setup(app, splash):
    wizard = SetupWizard()
    app.wizard = wizard
    
    def on_wizard_finished(result):
        # Result 1 means Accepted/Finished
        if result == 1 and settings.is_setup_completed():
            finalize_startup(app, splash, True)
        else:
            sys.exit(0) # Setup cancelled

    wizard.finished.connect(on_wizard_finished)
    splash.finish(wizard)
    wizard.show()

def finalize_startup(app, splash, mic_ok):
    # Initialize main components
    main_window = MainWindow()
    tray = SystemTray(main_window)
    
    # Keep references to avoid garbage collection
    app.main_window = main_window
    app.tray = tray
    
    tray.show()
    logger.info("System Tray initialized.")
    
    if splash.isVisible():
        splash.finish(main_window)
        
    main_window.show()
    
    if mic_ok:
        # Show idle state
        main_window.update_status("IDLE - Waiting for 'Hey Gudiya'")
        tray.notify("Gourity", "Microphone is active. Listening in background...")
        
        # Start background audio worker
        audio_worker = AudioWorker()
        
        # Connect signals
        audio_worker.transcription_ready.connect(main_window.append_transcription)
        audio_worker.status_changed.connect(main_window.update_status)
        
        # Keep a reference to prevent garbage collection
        app.audio_worker = audio_worker
        
        # Start the thread
        audio_worker.start()
    else:
        main_window.update_status("No Microphone Detected")

if __name__ == "__main__":
    main()
