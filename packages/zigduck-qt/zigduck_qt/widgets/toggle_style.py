from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsDropShadowEffect

from ..utils import LIGHT_TYPES, color_from_state


def apply_toggle_appearance(button, device, state):
    """Apply the canonical ON/OFF and colour treatment to a device toggle."""
    state = state or {}
    is_on = state.get("state") == "ON"
    button.setText("On" if is_on else "Off")
    button.setObjectName("togglePillOn" if is_on else "togglePillOff")
    button.setGraphicsEffect(None)
    button.setStyleSheet("")

    if not is_on or (device or {}).get("type") not in LIGHT_TYPES:
        return

    hex_value = color_from_state(state)
    if not hex_value:
        return
    color = QColor(hex_value)
    if not color.isValid():
        return

    text_color = "#000000" if color.lightness() >= 150 else "#ffffff"
    button.setStyleSheet(
        f"background-color: {color.name()};"
        f"color: {text_color};"
        f"border: 1px solid {color.name()};"
    )
    glow = QGraphicsDropShadowEffect(button)
    glow.setBlurRadius(18)
    glow.setOffset(0, 0)
    glow.setColor(color)
    button.setGraphicsEffect(glow)
