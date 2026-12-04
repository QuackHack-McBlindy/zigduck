import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QLabel

ICONS_DIR = Path(__file__).parent / "icons"
MDI_DIR = ICONS_DIR / "mdi"


def _log(msg: str) -> None:
    print(f"Zigduck[icons] {msg}", file=sys.stderr)


# One-time startup diagnostic — logged exactly once per process.
_log(f"ICONS_DIR = {ICONS_DIR}")
_log(f"ICONS_DIR exists = {ICONS_DIR.exists()}")
_log(f"MDI_DIR  = {MDI_DIR}")
_log(f"MDI_DIR  exists = {MDI_DIR.exists()}")
if MDI_DIR.exists():
    svgs = list(MDI_DIR.glob("*.svg"))
    _log(f"MDI_DIR contains {len(svgs)} *.svg files")
    _log(f"sample: {[p.name for p in svgs[:8]]}")
else:
    _log("MDI_DIR is missing — no SVG icons will load")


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


def _resolve_mdi_path(key: str) -> Path | None:
    """Try every naming convention we might encounter."""
    for candidate in (
        MDI_DIR / f"{key}-symbolic.svg",
        MDI_DIR / f"{key}.svg",
        MDI_DIR / key,                       # if the file has no extension
    ):
        if candidate.exists():
            return candidate
    return None


def icon_widget(name: str | None, size: int = 16) -> QLabel:
    label = QLabel()
    label.setAlignment(Qt.AlignCenter)
    if not name:
        label.setText("•")
        label.setStyleSheet(f"font-size: {size - 1}px;")
        label.setFixedWidth(size + 6)
        return label

    key = name.replace("mdi:", "")
    if key.startswith("fa-"):
        label.setText(FA_EMOJI.get(key, "▫"))
        label.setStyleSheet(f"font-size: {size - 1}px;")
        label.setFixedWidth(size + 6)
        return label

    path = _resolve_mdi_path(key)
    if path:
        pix = QIcon(str(path)).pixmap(size, size)
        if not pix.isNull():
            label.setPixmap(pix)
            label.setFixedWidth(size + 6)
            return label
        _log(f"pixmap null for {path} (key={key})")
    else:
        _log(f"no SVG for key={key!r} (name={name!r}) — tried {MDI_DIR}/")

    label.setText(MDI_EMOJI.get(key, "•"))
    label.setStyleSheet(f"font-size: {size - 1}px;")
    label.setFixedWidth(size + 6)
    return label
