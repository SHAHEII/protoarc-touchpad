# SPDX-License-Identifier: GPL-3.0-or-later
"""Purple accent theme that follows the desktop light or dark scheme."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPalette, QPixmap
from PySide6.QtWidgets import QApplication

from protoarc_touchpad import APP_ID, APP_NAME


@dataclass(frozen=True)
class Colors:
    bg: str
    sidebar: str
    card: str
    border: str
    text: str
    muted: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    success: str
    warning: str
    danger: str
    input_bg: str
    on_accent: str


DARK = Colors(
    bg="#14121C",
    sidebar="#191622",
    card="#221E2E",
    border="#3A334C",
    text="#F4F1FB",
    muted="#A79FBE",
    accent="#7C5CBF",
    accent_hover="#9274D4",
    accent_pressed="#6246A8",
    accent_soft="rgba(124, 92, 191, 0.22)",
    success="#3DDC97",
    warning="#E6B450",
    danger="#F07178",
    input_bg="#18151F",
    on_accent="#FFFFFF",
)

LIGHT = Colors(
    bg="#F6F4FB",
    sidebar="#EFEAF8",
    card="#FFFFFF",
    border="#DDD6EA",
    text="#1C1730",
    muted="#655E7C",
    accent="#6B46C1",
    accent_hover="#7D58D2",
    accent_pressed="#5536A4",
    accent_soft="rgba(107, 70, 193, 0.14)",
    success="#0E8A5B",
    warning="#8A6200",
    danger="#B4233C",
    input_bg="#FFFFFF",
    on_accent="#FFFFFF",
)


def colors_for(app: QApplication) -> Colors:
    import os

    forced = os.environ.get("PROTOARC_THEME", "").strip().lower()
    if forced == "dark":
        return DARK
    if forced == "light":
        return LIGHT
    scheme = app.styleHints().colorScheme()
    if scheme == Qt.ColorScheme.Dark:
        return DARK
    if scheme == Qt.ColorScheme.Light:
        return LIGHT
    window = app.palette().color(QPalette.ColorRole.Window)
    return DARK if window.lightness() < 128 else LIGHT


def stylesheet(colors: Colors) -> str:
    return f"""
    QWidget#root {{
        background: {colors.bg};
        color: {colors.text};
    }}
    QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget {{
        background: transparent;
        border: none;
    }}
    QFrame#sidebar {{
        background: {colors.sidebar};
        border-right: 1px solid {colors.border};
    }}
    QFrame#card {{
        background: {colors.card};
        border: 1px solid {colors.border};
        border-radius: 14px;
    }}
    QLabel#pageTitle {{
        font-size: 22px;
        font-weight: 650;
    }}
    QLabel#sectionTitle {{
        font-size: 15px;
        font-weight: 650;
    }}
    QLabel#heroState {{
        font-size: 26px;
        font-weight: 650;
    }}
    QLabel#muted, QLabel#pageSubtitle {{
        color: {colors.muted};
    }}
    QLabel#brand {{
        font-size: 16px;
        font-weight: 650;
    }}
    QPushButton#nav {{
        text-align: left;
        padding: 10px 12px;
        border: none;
        border-radius: 10px;
        background: transparent;
        color: {colors.text};
    }}
    QPushButton#nav:hover {{
        background: {colors.accent_soft};
    }}
    QPushButton#nav:checked {{
        background: {colors.accent_soft};
        font-weight: 650;
    }}
    QPushButton#primary {{
        background: {colors.accent};
        color: {colors.on_accent};
        border: none;
        border-radius: 9px;
        padding: 8px 16px;
        font-weight: 650;
    }}
    QPushButton#primary:hover {{
        background: {colors.accent_hover};
    }}
    QPushButton#primary:pressed {{
        background: {colors.accent_pressed};
    }}
    QPushButton#primary:disabled {{
        background: {colors.border};
        color: {colors.muted};
    }}
    QPushButton#secondary {{
        background: transparent;
        color: {colors.text};
        border: 1px solid {colors.border};
        border-radius: 9px;
        padding: 8px 16px;
    }}
    QPushButton#secondary:hover {{
        border-color: {colors.accent};
    }}
    QLineEdit, QComboBox, QPlainTextEdit, QTableWidget, QListWidget {{
        background: {colors.input_bg};
        color: {colors.text};
        border: 1px solid {colors.border};
        border-radius: 8px;
        padding: 4px;
        selection-background-color: {colors.accent};
        selection-color: {colors.on_accent};
    }}
    QHeaderView::section {{
        background: {colors.card};
        color: {colors.muted};
        border: none;
        padding: 6px;
    }}
    QTableWidget {{
        gridline-color: {colors.border};
    }}
    QProgressBar {{
        border: none;
        background: {colors.border};
        border-radius: 6px;
        text-align: center;
        color: {colors.text};
        min-height: 14px;
    }}
    QProgressBar::chunk {{
        background: {colors.accent};
        border-radius: 6px;
    }}
    QSlider::groove:horizontal {{
        height: 6px;
        background: {colors.border};
        border-radius: 3px;
    }}
    QSlider::handle:horizontal {{
        width: 16px;
        margin: -6px 0;
        border-radius: 8px;
        background: {colors.accent};
    }}
    QCheckBox {{
        spacing: 8px;
    }}
    QStatusBar {{
        background: {colors.sidebar};
        color: {colors.muted};
    }}
    """


def apply_theme(app: QApplication) -> Colors:
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationDomain("io.github.shaheii")
    app.setDesktopFileName(APP_ID)
    app.setStyle("Fusion")
    colors = colors_for(app)
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(colors.bg))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(colors.text))
    palette.setColor(QPalette.ColorRole.Base, QColor(colors.input_bg))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(colors.card))
    palette.setColor(QPalette.ColorRole.Text, QColor(colors.text))
    palette.setColor(QPalette.ColorRole.Button, QColor(colors.card))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(colors.text))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(colors.accent))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(colors.on_accent))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(colors.muted))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(colors.card))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(colors.text))
    palette.setColor(QPalette.ColorRole.Link, QColor(colors.accent))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet(colors))
    app.setWindowIcon(build_icon())
    return colors


def build_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size / 128, size / 128)
        plate = QPainterPath()
        plate.addRoundedRect(6, 6, 116, 116, 28, 28)
        painter.fillPath(plate, QColor("#1A1428"))
        pad = QPainterPath()
        pad.addRoundedRect(28, 38, 72, 50, 12, 12)
        painter.fillPath(pad, QColor("#7C5CBF"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(57, 52, 14, 14)
        painter.setBrush(QColor(255, 255, 255, 150))
        painter.drawRoundedRect(36, 76, 20, 4, 2, 2)
        painter.setBrush(QColor(255, 255, 255, 100))
        painter.drawRoundedRect(72, 76, 20, 4, 2, 2)
        painter.setBrush(QColor("#C4B5FD"))
        painter.drawEllipse(90, 22, 12, 12)
        painter.end()
        icon.addPixmap(pixmap)
    return icon


def status_color(state: str, colors: Colors) -> str:
    return {
        "connected": colors.success,
        "pairing": colors.accent,
        "off": colors.warning,
        "unavailable": colors.danger,
    }.get(state, colors.muted)
