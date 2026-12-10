from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from ..icons import icon_widget
from ..utils import (
    LIGHT_TYPES, ONOFF_TYPES, battery_color, color_from_state,
    is_offline, is_truthy, sort_key,
)


class DeviceCard(QFrame):
    clicked = Signal(dict)
    toggled = Signal(dict, str)

    def __init__(self, device: dict, state: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("deviceCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.setMinimumHeight(96)
        self.setMinimumWidth(200)

        self.device = device
        self._state = state or {}
        self._build()


    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(icon_widget(self.device.get("icon"), 18))
        self._name = QLabel(self.device.get("friendly_name", "?"))
        self._name.setObjectName("deviceCardName")
        header.addWidget(self._name, 1)
        root.addLayout(header)

        self._body = QWidget()
        self._body_lay = QVBoxLayout(self._body)
        self._body_lay.setContentsMargins(0, 0, 0, 0)
        self._body_lay.setSpacing(6)
        root.addWidget(self._body, 1)

        self._render_body()

    def _render_body(self) -> None:
        while self._body_lay.count():
            item = self._body_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        offline = is_offline(self._state)
        self.setProperty("offline", "true" if offline else "false")
        self.style().unpolish(self)
        self.style().polish(self)

        if offline:
            warn = QLabel("⚠️ offline")
            warn.setObjectName("deviceCardWarn")
            self._body_lay.addWidget(warn)

        dev_type = self.device.get("type")

        if dev_type in ONOFF_TYPES:
            self._body_lay.addWidget(self._build_toggle())
        else:
            value = self._value_for_sensor()
            if value is not None:
                lbl = QLabel(value)
                lbl.setObjectName("deviceCardValue")
                self._body_lay.addWidget(lbl)

        badges = self._build_badges()
        if badges:
            self._body_lay.addWidget(badges)

    def _build_toggle(self) -> QWidget:
        is_on = self._state.get("state") == "ON"
        btn = QPushButton("On" if is_on else "Off")
        btn.setObjectName("togglePillOn" if is_on else "togglePillOff")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(26)

        if is_on and self.device.get("type") in LIGHT_TYPES:
            hex_val = color_from_state(self._state)
            if hex_val:
                btn.setStyleSheet(
                    f"background-color: {hex_val}; color: #000;"
                )

        def _toggle(e):
            e.stopPropagation()
            self.toggled.emit(self.device, "toggle")

        btn.mousePressEvent = _toggle
        return btn

    def _value_for_sensor(self) -> str | None:
        st = self._state
        if "temperature" in st:
            return f"{st['temperature']}°C"
        if "power" in st:
            try:
                return f"{float(st['power']):.0f} W"
            except Exception:
                pass
        if "occupancy" in st:
            return "motion" if is_truthy(st["occupancy"]) else "clear"
        if "contact" in st:
            return "open" if not is_truthy(st["contact"]) else "closed"
        if "battery" in st:
            return f"{st['battery']}%"
        if st.get("state"):
            return str(st["state"])
        return None

    def _build_badges(self) -> QWidget | None:
        st = self._state
        items = []
        if "battery" in st:
            try:
                b = int(st["battery"])
                items.append(f"🔋 {b}%")
            except Exception:
                pass
        if "temperature" in st:
            items.append(f"🌡 {st['temperature']}°C")
        if "power" in st:
            try:
                items.append(f"⚡ {float(st['power']):.0f}W")
            except Exception:
                pass
        if not items:
            return None
        w = QLabel("  ".join(items))
        w.setObjectName("deviceCardBadges")
        return w


    def update_state(self, state: dict) -> None:
        self._state = state or {}
        self._render_body()


    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.device)
        super().mousePressEvent(e)
