import asyncio

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QSlider,
    QVBoxLayout, QWidget,
)

from ..icons import icon_widget


class TvDetailDialog(QDialog):
    def __init__(self, controller, tv, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.tv = tv
        self.setWindowTitle(tv.get("friendly_name", "TV"))
        self.setMinimumWidth(440)
        self._volume_timer = None
        self._build()
        controller.states_changed.connect(self._on_states_changed)

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        st = self.controller.tv_get_state(self.tv["tvKey"])

        header = QHBoxLayout()
        header.addWidget(icon_widget("mdi:television", 26))
        title = QLabel(self.tv.get("friendly_name", "?"))
        title.setObjectName("detailTitle")
        header.addWidget(title, 1)
        if self.tv.get("is_default"):
            d = QLabel("DEFAULT")
            d.setStyleSheet("color: #2ecc71; font-weight: 700;")
            header.addWidget(d)
        root.addLayout(header)


        prow = QHBoxLayout()
        self._power_btn = QPushButton("On" if st["power"] else "Off")
        self._power_btn.setObjectName(
            "togglePillOn" if st["power"] else "togglePillOff")
        self._power_btn.setFixedHeight(32)
        self._power_btn.clicked.connect(self._toggle_power)
        prow.addWidget(self._power_btn)

        find = QPushButton("📱 Find")
        find.setObjectName("togglePillOff")
        find.setFixedHeight(32)
        find.clicked.connect(
            lambda: asyncio.create_task(self.controller.tv_send(self.tv, "call")))
        prow.addWidget(find)
        prow.addStretch(1)
        root.addLayout(prow)

        vrow = QHBoxLayout()
        vrow.addWidget(QLabel("🔊"))
        self._vol_slider = QSlider(Qt.Horizontal)
        self._vol_slider.setRange(0, 100)
        self._vol_slider.setValue(st["volume"])
        self._vol_slider.valueChanged.connect(self._on_volume_changed)
        vrow.addWidget(self._vol_slider, 1)
        self._vol_label = QLabel(f"{st['volume']}%")
        self._vol_label.setFixedWidth(44)
        self._vol_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        vrow.addWidget(self._vol_label)
        root.addLayout(vrow)

        trow = QHBoxLayout()
        for label, typ in [("⏮", "prev"), ("⏯", "pause"), ("⏭", "next")]:
            b = QPushButton(label)
            b.setObjectName("togglePillOff")
            b.setFixedHeight(36)
            b.clicked.connect(
                lambda _=False, t=typ: asyncio.create_task(
                    self.controller.tv_send(self.tv, t)))
            trow.addWidget(b, 1)
        root.addLayout(trow)


        root.addWidget(QLabel("Remote"))
        dpad = QVBoxLayout()
        dpad.setSpacing(4)
        for up in [("▲", "nav_up"), ("◀", "nav_left"), ("●", "nav_select"),
                   ("▶", "nav_right"), ("▼", "nav_down")]:
            row = QHBoxLayout()
            row.addStretch(1)
            b = QPushButton(up[0])
            b.setFixedSize(46, 46)
            b.clicked.connect(
                lambda _=False, t=up[1]: asyncio.create_task(
                    self.controller.tv_send(self.tv, t)))
            row.addWidget(b)
            row.addStretch(1)
            dpad.addLayout(row)
        root.addLayout(dpad)


        row = QHBoxLayout()
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        root.addLayout(row)

    def _on_states_changed(self, _states):
        st = self.controller.tv_get_state(self.tv["tvKey"])
        self._power_btn.setText("On" if st["power"] else "Off")
        self._power_btn.setObjectName(
            "togglePillOn" if st["power"] else "togglePillOff")
        self._power_btn.style().unpolish(self._power_btn)
        self._power_btn.style().polish(self._power_btn)

    def _toggle_power(self):
        st = self.controller.tv_get_state(self.tv["tvKey"])
        st["power"] = not st["power"]
        self._on_states_changed(None)
        asyncio.create_task(
            self.controller.tv_send(self.tv, "on" if st["power"] else "off"))

    def _on_volume_changed(self, v):
        self._vol_label.setText(f"{v}%")
        if self._volume_timer:
            self._volume_timer.stop()
        self._volume_timer = QTimer(self)
        self._volume_timer.setSingleShot(True)
        self._volume_timer.setInterval(500)
        self._volume_timer.timeout.connect(lambda: self._flush_volume(v))
        self._volume_timer.start()

    def _flush_volume(self, v):
        st = self.controller.tv_get_state(self.tv["tvKey"])
        asyncio.create_task(self.controller.tv_flush_volume(self.tv, st, v))
