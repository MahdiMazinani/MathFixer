"""Small reusable controls and local vector artwork."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

RESOURCES = Path(__file__).parent / "resources"
PATHS = {
    "file": "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z M14 2v6h6M8 12h8m-8 4h6",
    "formula": "M3 19h11m-9-2 8-7-8-7h11m0 12 5 5m-5 0 5-5",
    "image": "M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2M3 17l5-5 4 4 5-6 4 5M10 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0",
    "folder": "M3 5h6l2 3h9q2 0 2 2v8q0 2-2 2H4q-2 0-2-2V6q0-1 1-1zM2 11h20",
    "compare": "M12 2v20M8 5H4q-2 0-2 2v10q0 2 2 2h4M16 5h4q2 0 2 2v10q0 2-2 2h-4M5 9h3m-3 4h3m8-3h3m-3 5h3",
    "settings": "M3 6h4m4 0h10M3 12h11m4 0h3M3 18h4m4 0h10M11 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M11 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
    "help": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4.5 2.6Q12 12 12 14m0 3v.1",
    "moon": "M21 13a9 9 0 1 1-10-10 8 8 0 0 0 10 10Z",
    "sun": "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
    "add": "M12 5v14M5 12h14",
    "arrow": "M9 5l7 7-7 7",
    "shield": "M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8 12l3 3 5-6",
    "trash": "M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3m-5 4v7m4-7v7",
    "copy": "M10 8h9q2 0 2 2v9q0 2-2 2h-9q-2 0-2-2v-9q0-2 2-2M4 16q-1 0-1-2V5q0-2 2-2h9q2 0 2 1",
    "check": "M5 12l5 5L20 6",
    "paste": "M8 5H6q-2 0-2 2v12q0 2 2 2h12q2 0 2-2V7q0-2-2-2h-2M8 3h8v4H8zM9 12h6m-6 4h4",
    "globe": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M2 12h20M12 2C6 6 6 18 12 22 18 18 18 6 12 2Z",
}


@lru_cache(maxsize=1)
def install_fonts():
    return QFontDatabase.addApplicationFont(str(RESOURCES / "Vazirmatn.ttf"))


@lru_cache(maxsize=80)
def symbol(name, color="#6582AC", size=20, mirror=False):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path stroke="{color}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" fill="none" d="{PATHS[name]}"/></svg>'
    renderer = QSvgRenderer(svg.encode())
    image = QPixmap(2 * size, 2 * size)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    if mirror:
        painter.translate(2 * size, 0)
        painter.scale(-1, 1)
    renderer.render(painter)
    painter.end()
    image.setDevicePixelRatio(2)
    return image


def label(text, role=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(role)
    return widget


def glyph(name, color, size=20, mirror=False):
    widget = label("")
    widget.setPixmap(symbol(name, color, size, mirror))
    widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return widget


def button(text, callback, role="", icon="", color="#6985AE"):
    b = QPushButton(text)
    b.setAutoDefault(False)
    b.setObjectName(role)
    if icon:
        b.setIcon(QIcon(symbol(icon, "#FFFFFF" if role == "primary" else color, 18)))
        b.setIconSize(QSize(18, 18))
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if callback is not None:
        b.clicked.connect(callback)
    return b


def tile(text, note, icon, callback, rtl, *, nav=False, active=False):
    """Use a real focusable push button for the whole tile, including the arrow."""
    role = ("navActive" if active else "nav") if nav else "shortcut"
    b = button("", callback, role)
    b.setAccessibleName(text)
    b.setAccessibleDescription(note)
    row = QHBoxLayout(b)
    row.setSpacing(11)
    row.setContentsMargins(*((14, 6, 14, 6) if nav else (18, 14, 18, 14)))
    badge = glyph(
        icon,
        ("#fff" if active else "#A9BDDB") if nav else ("#149C90" if icon == "image" else "#4375EF"),
        20 if nav else 24,
    )
    if not nav:
        badge.setObjectName("mint" if icon == "image" else "blue")
        badge.setFixedSize(44, 44)
    row.addWidget(badge)
    col = QVBoxLayout()
    col.setSpacing(2)
    title = label(text, "navTitle" if nav else "tileTitle")
    col.addWidget(title)
    if note:
        desc = label(note, "subtitle")
        desc.setWordWrap(True)
        col.addWidget(desc)
    row.addLayout(col, 1)
    if not nav:
        row.addWidget(glyph("arrow", "#8497B3", 17, rtl))
    b.setMinimumHeight(46 if nav else 94)
    for child in b.findChildren(QWidget):
        child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    return b


class Waves(QWidget):
    """A subtle family of parametric waves on the navigation rail."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(96)
        self.setMaximumHeight(145)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        import math

        from PySide6.QtGui import QColor, QPainterPath, QPen

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i in range(19):
            path = QPainterPath()
            for step in range(101):
                x = step / 100
                y = (
                    0.51
                    + (0.33 - 0.011 * i) * math.sin(5.5 * x + 0.066 * i + 0.1)
                    + 0.012 * (i - 9)
                )
                (path.lineTo if step else path.moveTo)(x * self.width(), y * self.height())
            color = QColor(50, 121 + 5 * i, 245 - i * 2, 76)
            painter.setPen(QPen(color, 1))
            painter.drawPath(path)
        painter.end()
