import os
from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QApplication, QStyle, QWidget
from PySide6.QtGui import QAction, QIcon

from config import settings

class SystemTray(QSystemTrayIcon):
    def __init__(self, main_window: QWidget, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        
        icon_path = os.path.join(settings.BASE_DIR, "ui", "assets", "logo.ico")
        self.setIcon(QIcon(icon_path))
        self.setToolTip("Gourity Assistant")
        
        self.menu = QMenu()
        
        show_action = QAction("Show Window", self.menu)
        show_action.triggered.connect(self.show_window)
        self.menu.addAction(show_action)
        
        quit_action = QAction("Quit", self.menu)
        quit_action.triggered.connect(QApplication.instance().quit)
        self.menu.addAction(quit_action)
        
        self.setContextMenu(self.menu)
        
        self.activated.connect(self.on_tray_icon_activated)
        
    def on_tray_icon_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.show_window()
            
    def show_window(self):
        self.main_window.show()
        self.main_window.raise_()
        self.main_window.activateWindow()
        
    def notify(self, title: str, message: str):
        if self.supportsMessages():
            self.showMessage(title, message, QSystemTrayIcon.Information, 2000)
