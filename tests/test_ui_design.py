import os

from PySide6.QtWidgets import QApplication, QSplashScreen

from ui.main_window import MainWindow
from ui.animations.splash_screen import AppSplashScreen


def test_main_window_and_splash_support_polished_components():
    app = QApplication.instance() or QApplication([])

    main = MainWindow()
    splash = AppSplashScreen()

    assert isinstance(main, MainWindow)
    assert isinstance(splash, QSplashScreen)
    assert hasattr(main, "top_bar")
    assert hasattr(main, "content_panel")
    assert hasattr(main, "transcription_display")
    assert hasattr(main, "status_label")
    assert hasattr(splash, "status_label")
