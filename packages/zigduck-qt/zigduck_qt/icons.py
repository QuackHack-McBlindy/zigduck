import PySide6.QtSvg  # noqa: F401

from pathlib import Path
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel

ICONS_DIR = Path(__file__).parent / "icons"
MDI_DIR = ICONS_DIR / "mdi"

_SYMBOLIC_COLOR = QColor("#e6e6e6")

FA_EMOJI = {
    "fa-bitcoin": "₿", "fa-monero": "ɱ", "fa-bolt": "⚡",
    "fa-thermometer-half": "🌡", "fa-calendar": "📅",
    "fa-chart-line": "📈", "fa-fire": "🔥", "fa-tint": "💧",
}

MDI_EMOJI = {
    "ceiling-light": "💡", "lightbulb": "💡", "weather-night": "🌙",
    "chandelier": "🕯️", "gesture-tap-button": "🔘", "water": "💧",
    "motion-sensor": "👁️", "remote": "📱", "toggle-switch": "🔘",
    "spotlight": "🔦", "power-socket-eu": "🔌", "smoke-detector": "🚨",
    "door": "🚪", "door-open": "🚪", "led-strip-variant": "🌈",
    "blinds": "🪟", "home": "🏠", "duck": "🦆", "sofa": "🛋️",
    "stove": "🍳", "bed": "🛏️", "television": "📺", "toilet": "🚽",
    "dots-horizontal": "⋯", "lamp": "💡", "floor-lamp": "🛋️",
    "wall-sconce-round": "🔆", "light-switch": "🔘", "power": "⏻",
    "music": "🎵", "movie": "🎬", "gamepad-variant": "🎮",
    "alarm": "⏰", "timer": "⏱️", "desktop-tower": "🖥️",
    "nas": "🗄️", "server": "🖥️", "server-network": "🖥️", "laptop": "💻",
}

MDI_TEXT = {
    "bed": "B", "door": "D", "food-fork-drink": "K", "sofa": "S",
    "dots-horizontal": "·", "television": "TV", "toilet": "WC",
    "ceiling-light": "L", "lightbulb": "L", "floor-lamp": "L",
    "lamp": "L", "spotlight": "L", "chandelier": "L",
    "power-socket-eu": "P", "smoke-detector": "!",
    "water": "W", "blinds": "B", "motion-sensor": "M",
    "remote": "R", "power": "P", "toggle-switch": "T",
}

FA_PREFIXES = ("fab ", "fas ", "far ", "fa ")


def _text_label(text: str, size: int) -> QLabel:
    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setStyleSheet(f"font-size: {size - 1}px; font-weight: 600;")
    lbl.setFixedWidth(size + 6)
    return lbl


def _resolve_mdi(key: str) -> Path | None:
    for name in (
        f"{key}-symbolic.svg",
        f"{key}.svg",
        f"{key}-symbolic.png",
        f"{key}.png",
    ):
        p = MDI_DIR / name
        if p.exists():
            return p
    return None


def svg_to_pixmap(path: Path, size: int, color: QColor | None = _SYMBOLIC_COLOR) -> QPixmap | None:
    try:
        renderer = QSvgRenderer(str(path))
    except Exception:
        return None
    if not renderer.isValid():
        return None
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing, True)
    renderer.render(painter)
    if color is not None:
        painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
        painter.fillRect(pix.rect(), color)
    painter.end()
    return pix


def icon_pixmap(name: str | None, size: int = 16, color: QColor | None = _SYMBOLIC_COLOR) -> QPixmap | None:
    if not name:
        return None
    n = str(name).strip()
    if n.startswith("mdi:"):
        n = n[4:]
    path = _resolve_mdi(n)
    if path is None:
        return None
    return svg_to_pixmap(path, size, color)


def icon_widget(name: str | None, size: int = 16) -> QLabel:
    if not name:
        return _text_label("•", size)

    n = str(name).strip()

    if n.startswith(FA_PREFIXES):
        parts = n.split(None, 1)
        key = parts[1] if len(parts) > 1 else n
        return _text_label(FA_EMOJI.get(key, "▫"), size)
    if n.startswith("fa-"):
        return _text_label(FA_EMOJI.get(n, "▫"), size)

    key = n[4:] if n.startswith("mdi:") else n

    pix = icon_pixmap(key, size)
    if pix is not None and not pix.isNull():
        lbl = QLabel()
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setPixmap(pix)
        lbl.setFixedWidth(size + 6)
        return lbl

    return _text_label(
        MDI_EMOJI.get(key) or MDI_TEXT.get(key) or "•", size)
