
import asyncio

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QGraphicsDropShadowEffect,
)

from ..icons import icon_widget
from ..utils import (
    ONOFF_TYPES, battery_color, color_from_state,
    is_offline, is_truthy,
)


class DeviceRow(QFrame):
    clicked = Signal(dict)
    toggled = Signal(dict, str)

    def __init__(self, device: dict, state: dict, controller=None, parent=None):
        super().__init__(parent)
        self.setObjectName("deviceRow")
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.setFixedHeight(44)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.device = device
        self.controller = controller
        self._state = state or {}
        self._build()

    def _build(self):
        root = self.layout()
        if root is None:
            root = QHBoxLayout(self)
        else:
            while root.count():
                item = root.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.deleteLater()

        root.setContentsMargins(10, 6, 10, 6)
        root.setSpacing(8)

        offline = is_offline(self._state)
        self.setProperty("offline", "true" if offline else "false")
        self.style().unpolish(self)
        self.style().polish(self)

        if offline:
            root.addWidget(QLabel("⚠️"))

        root.addWidget(icon_widget(self.device.get("icon"), 16))

        name = self.device.get("friendly_name", "?")
        name_lbl = QLabel(name)
        name_lbl.setObjectName("deviceRowName")
        name_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        name_lbl.setToolTip(name)

        if offline:
            name_lbl.setStyleSheet("color: #f39c12; font-weight: 600;")

        root.addWidget(name_lbl, 1)

        self._add_badges(root)

        if self.device.get("type") in ONOFF_TYPES:
            root.addWidget(self._build_toggle())

        if self._state.get("position") is not None:
            up = QPushButton("↑")
            up.setToolTip("Open")
            up.setFixedSize(28, 26)
            up.clicked.connect(lambda: self._send_command("OPEN"))
            root.addWidget(up)

            down = QPushButton("↓")
            down.setToolTip("Close")
            down.setFixedSize(28, 26)
            down.clicked.connect(lambda: self._send_command("CLOSE"))
            root.addWidget(down)

    def _send_command(self, command):
        if self.controller:
            asyncio.create_task(
                self.controller.set_device_state(self.device, command)
            )

    def _add_badges(self, root):
        st = self._state

        if "temperature" in st:
            root.addWidget(QLabel(f"🌡 {st['temperature']}°C"))

        if "occupancy" in st:
            occ = is_truthy(st["occupancy"])
            lbl = QLabel("👁 motion" if occ else "👁 clear")
            if occ:
                lbl.setStyleSheet("font-weight: 700;")
            root.addWidget(lbl)

        if "battery" in st:
            try:
                b = int(st["battery"])
                lbl = QLabel(f"🔋 {b}%")
                lbl.setStyleSheet(
                    f"color: {battery_color(b)}; font-weight: 600;"
                )
                root.addWidget(lbl)
            except (TypeError, ValueError):
                pass

        if "contact" in st:
            opened = not is_truthy(st["contact"])
            root.addWidget(QLabel("open" if opened else "close"))

        if "power" in st and self.device.get("type") not in ONOFF_TYPES:
            try:
                root.addWidget(QLabel(f"⚡ {float(st['power']):.0f}W"))
            except (TypeError, ValueError):
                pass
                

    def _build_toggle(self):
        is_on = self._state.get("state") == "ON"
        btn = QPushButton("On" if is_on else "Off")
        btn.setObjectName("togglePillOn" if is_on else "togglePillOff")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(24)

        btn.setGraphicsEffect(None)
        btn.setStyleSheet("")

        if is_on:
            hex_val = color_from_state(self._state)

            if hex_val:
                btn.setStyleSheet(
                    f"background-color: {hex_val};"
                    f"color: #000;"
                    f"border: 1px solid {hex_val};"
                )

                glow = QGraphicsDropShadowEffect(btn)
                glow.setBlurRadius(18)
                glow.setOffset(0, 0)
                glow.setColor(QColor(hex_val))
                btn.setGraphicsEffect(glow)

        btn.clicked.connect(
            lambda: self.toggled.emit(self.device, "toggle")
        )
        return btn


    def update_state(self, state: dict) -> None:
        self._state = state or {}
        self._build()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.device)
        super().mousePressEvent(e)

