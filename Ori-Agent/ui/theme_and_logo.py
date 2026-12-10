import winreg
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QColor, QIcon, QPixmap, QPainter, QBrush, QPen, QLinearGradient


def is_windows_dark_mode() -> bool:
    """Windows system theme (Light vs Dark) detect karta hai"""
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        )
        value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        winreg.CloseKey(key)
        return value == 0
    except Exception:
        return False


def get_theme_palette(mode: str = "auto") -> dict:
    dark = is_windows_dark_mode() if mode == "auto" else (mode == "dark")

    if dark:
        # Dark Mode: Warm Charcoal-Espresso + Luminous Yellow/Amber
        return {
            "is_dark": True,
            "bg_main": "#12110F",
            "bg_card": "#1C1A17",
            "bg_sub": "#26231F",
            "border": "#38332C",
            "accent": "#FBBF24",        # Vibrant Amber Yellow
            "accent_hover": "#FCD34D",
            "accent_text": "#12110F",
            "text_primary": "#FAF6EE",
            "text_secondary": "#B8AFA2",
            "success_bg": "#143323",
            "success_fg": "#4ADE80",
            "error_bg": "#3B1515",
            "error_fg": "#F87171",
            "pill_bg": "rgba(24, 22, 19, 248)"
        }
    else:
        # Default Light Mode: Warm Beige + Rich Yellow/Amber
        return {
            "is_dark": False,
            "bg_main": "#F5EFE6",        # Signature Warm Beige
            "bg_card": "#FAF7F2",        # Soft Cream Card
            "bg_sub": "#EDE4D7",         # Muted Sand Input/Table Header
            "border": "#D9CEBE",
            "accent": "#EAB308",         # Rich Yellow-Gold
            "accent_hover": "#CA8A04",
            "accent_text": "#1C1917",
            "text_primary": "#1C1917",
            "text_secondary": "#57534E",
            "success_bg": "#DCFCE7",
            "success_fg": "#15803D",
            "error_bg": "#FEE2E2",
            "error_fg": "#B91C1C",
            "pill_bg": "rgba(250, 247, 242, 248)"
        }


def create_ori_logo_pixmap(size: int = 64) -> QPixmap:
    """Custom Geometric ORI Brand Logo (Amber-Gold Ring + Neural Core)"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Outer Gold-Amber Gradient Ring
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#FDE047"))
    grad.setColorAt(0.5, QColor("#F59E0B"))
    grad.setColorAt(1.0, QColor("#B45309"))

    margin = size * 0.08
    outer_rect = QRectF(margin, margin, size - 2 * margin, size - 2 * margin)
    painter.setBrush(QBrush(grad))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(outer_rect)

    # Inner Charcoal/Espresso Core
    inner_margin = size * 0.25
    inner_rect = QRectF(inner_margin, inner_margin, size - 2 * inner_margin, size - 2 * inner_margin)
    painter.setBrush(QBrush(QColor("#1C1917")))
    painter.drawEllipse(inner_rect)

    # Center Glowing Amber Spark
    core_margin = size * 0.40
    core_rect = QRectF(core_margin, core_margin, size - 2 * core_margin, size - 2 * core_margin)
    painter.setBrush(QBrush(QColor("#FACC15")))
    painter.drawEllipse(core_rect)

    # Subtle Orbit Arc
    pen = QPen(QColor("#FEF08A"), max(1.5, size * 0.03))
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    arc_margin = size * 0.16
    painter.drawArc(QRectF(arc_margin, arc_margin, size - 2 * arc_margin, size - 2 * arc_margin), 30 * 16, 110 * 16)

    painter.end()
    return pixmap


def create_ori_icon() -> QIcon:
    return QIcon(create_ori_logo_pixmap(64))