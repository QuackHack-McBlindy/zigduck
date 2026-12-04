from pathlib import Path
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QLabel

ICONS_DIR = Path(__file__).parent / "icons"
MDI_DIR = ICONS_DIR / "mdi"


def _log(msg: str) -> None:
    print(f"Zigduck[icons] {msg}", file=sys.stderr)


_log(f"ICONS_DIR = {ICONS_DIR}")
_log(f"MDI_DIR exists = {MDI_DIR.exists()}")
if MDI_DIR.exists():
    _log(f"MDI_DIR svg={len(list(MDI_DIR.glob('*.svg')))} "
         f"png={len(list(MDI_DIR.glob('*.png')))}")



_SVG_OK: bool | None = None


def _svg_available() -> bool:
    global _SVG_OK
    if _SVG_OK is not None:
        return _SVG_OK
    if not MDI_DIR.exists():
        _SVG_OK = False
        _log("SVG plugin check: no mdi dir")
        return False
    probe = next(MDI_DIR.glob("*.svg"), None)
    if probe is None:
        _SVG_OK = False
        _log("SVG plugin check: no .svg to probe")
        return False
    pix = QIcon(str(probe)).pixmap(16, 16)
    _SVG_OK = not pix.isNull()
    _log(f"SVG plugin available: {_SVG_OK} (probe={probe.name})")
    return _SVG_OK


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

_MISSING_MDI: set[str] = set()


def _resolve_mdi(key: str) -> Path | None:
    """PNG first (no plugin needed), SVG as fallback."""
    for name in (
        f"{key}-symbolic.png",
        f"{key}.png",
        f"{key}-symbolic.svg",
        f"{key}.svg",
    ):
        p = MDI_DIR / name
        if p.exists():
            return p
    if key not in _MISSING_MDI:
        _MISSING_MDI.add(key)
        _log(f"MDI icon not found on disk: {key}")
    return None


def _text_label(text: str, size: int) -> QLabel:
    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setStyleSheet(f"font-size: {size - 1}px; font-weight: 600;")
    lbl.setFixedWidth(size + 6)
    return lbl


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

    if _svg_available():
        path = _resolve_mdi(key)
        if path:
            ico = QIcon(str(path))
            pix = ico.pixmap(size, size)
            if not pix.isNull():
                lbl = QLabel()
                lbl.setAlignment(Qt.AlignCenter)
                lbl.setPixmap(pix)
                lbl.setFixedWidth(size + 6)
                return lbl
            _log(f"pixmap null for {path}")
    else:

        for ext in ("-symbolic.png", ".png"):
            p = MDI_DIR / f"{key}{ext}"
            if p.exists():
                ico = QIcon(str(p))
                pix = ico.pixmap(size, size)
                if not pix.isNull():
                    lbl = QLabel()
                    lbl.setAlignment(Qt.AlignCenter)
                    lbl.setPixmap(pix)
                    lbl.setFixedWidth(size + 6)
                    return lbl

    return _text_label(
        MDI_EMOJI.get(key) or MDI_TEXT.get(key) or "•", size)
