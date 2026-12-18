import asyncio

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QVBoxLayout, QWidget,
)

from ..icons import icon_widget
from ..utils import (
    LIGHT_TYPES, ONOFF_TYPES, is_offline, is_truthy,
    color_from_state,
)
from .device_detail import _format_sensor


class DeviceCard(QFrame):
    clicked = Signal(dict)
    toggled = Signal(dict, str)

    def __init__(self, device: dict, state: dict, controller=None, parent=None):
        super().__init__(parent)
        self.setObjectName("deviceCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.setMinimumHeight(96)
        self.setMinimumWidth(120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self.device = device
        self.controller = controller
        self._state = state or {}
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(icon_widget(self.device.get("icon"), 18))

        name = self.device.get("friendly_name", "?")
        self._name = QLabel(name)
        self._name.setObjectName("deviceCardName")
        self._name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._name.setToolTip(name)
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
                lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                self._body_lay.addWidget(lbl)

        if dev_type == "blind" or self._state.get("position") is not None:
            self._body_lay.addWidget(self._build_blind_buttons())

        controls_widget = self._build_controls()
        if controls_widget:
            self._body_lay.addWidget(controls_widget)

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

        btn.clicked.connect(
            lambda: self.toggled.emit(self.device, "toggle"))
        return btn

    def _build_blind_buttons(self) -> QWidget:
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)

        def _send(state):
            if self.controller is None:
                return
            asyncio.create_task(
                self.controller.set_device_state(self.device, state))

        up = QPushButton("▲ Up")
        up.setObjectName("togglePillOff")
        up.setFixedHeight(26)
        up.clicked.connect(lambda: _send("OPEN"))

        down = QPushButton("▼ Down")
        down.setObjectName("togglePillOff")
        down.setFixedHeight(26)
        down.clicked.connect(lambda: _send("CLOSE"))

        h.addWidget(up)
        h.addWidget(down)
        h.addStretch(1)
        return row

    def _build_controls(self) -> QWidget | None:
        controls = self.device.get("controls") or {}
        if not controls or self.controller is None:
            return None

        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)

        for key, ctl in controls.items():
            cur = self._state.get(key)
            t = ctl.get("type")

            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(8)

            key_lbl = QLabel(key)
            key_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            key_lbl.setToolTip(key)
            h.addWidget(key_lbl)
            h.addStretch(1)

            if t == "sensor":
                val = QLabel(_format_sensor(key, cur))
                val.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
                h.addWidget(val)
            elif t == "bool":
                values = ctl.get("values") if isinstance(ctl.get("values"), list) else None
                if values and len(values) == 2:
                    on_payload, off_payload = str(values[0]), str(values[1])
                    is_on = str(cur) == on_payload
                else:
                    on_payload, off_payload = True, False
                    is_on = is_truthy(cur)

                btn = QPushButton("On" if is_on else "Off")
                btn.setObjectName("togglePillOn" if is_on else "togglePillOff")
                btn.setFixedHeight(24)
                btn.clicked.connect(
                    lambda _=False, k=key, c=ctl, on=is_on, op=on_payload, of=off_payload:
                    asyncio.create_task(
                        self.controller.set_control(
                            self.device, k, c, of if on else op)))
                h.addWidget(btn)
            else:
                val = QLabel(str(cur) if cur is not None else "—")
                val.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
                h.addWidget(val)

            v.addWidget(row)

        return box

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
        w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        w.setToolTip("  ".join(items))
        return w

    def update_state(self, state: dict) -> None:
        self._state = state or {}
        self._render_body()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.device)
        super().mousePressEvent(e)
