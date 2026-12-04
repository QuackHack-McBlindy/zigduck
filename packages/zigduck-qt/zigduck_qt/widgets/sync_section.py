import asyncio

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget,
)


class SyncSection(QFrame):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.setObjectName("syncSection")
        self._expanded = False
        self._brightness_timer = None

        self._build()
        controller.sync_changed.connect(lambda _: self._refresh_state())
        self._refresh_state()

    def _build(self):
        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(12, 8, 12, 8)
        self._outer.setSpacing(6)

        header = QHBoxLayout()
        self._expand_btn = QPushButton("▸ SYNC")
        self._expand_btn.setObjectName("syncTitle")
        self._expand_btn.setCursor(Qt.PointingHandCursor)
        self._expand_btn.clicked.connect(self._toggle_open)
        header.addWidget(self._expand_btn)
        header.addStretch(1)

        self._toggle_btn = QPushButton("Off")
        self._toggle_btn.setFixedHeight(26)
        self._toggle_btn.setCursor(Qt.PointingHandCursor)
        self._toggle_btn.clicked.connect(self._on_toggle)
        header.addWidget(self._toggle_btn)
        self._outer.addLayout(header)

        self._body = QWidget()
        self._body_lay = QVBoxLayout(self._body)
        self._body_lay.setContentsMargins(0, 0, 0, 0)
        self._body_lay.setSpacing(6)
        self._body.setVisible(False)
        self._outer.addWidget(self._body)

        self._build_mode_row()
        self._build_intensity_row()
        self._build_brightness_row()
        self._build_hdmi_row()

    def _build_mode_row(self):
        row = QHBoxLayout()
        self._mode_btns = {}
        for ui_mode, icon in [("music", "🎵"), ("movie", "🎬"), ("gaming", "🎮")]:
            b = QPushButton(icon)
            b.setFixedHeight(32)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(
                lambda _=False, m=ui_mode: asyncio.create_task(
                    self.controller.sync_set_mode(m)))
            row.addWidget(b, 1)
            self._mode_btns[ui_mode] = b
        self._body_lay.addLayout(row)

    def _build_intensity_row(self):
        row = QHBoxLayout()
        self._level_btns = {}
        for lvl in ("low", "medium", "high", "extreme"):
            b = QPushButton(lvl)
            b.setFixedHeight(24)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(
                lambda _=False, l=lvl: asyncio.create_task(
                    self.controller.sync_set_intensity(l)))
            row.addWidget(b, 1)
            self._level_btns[lvl] = b
        self._body_lay.addLayout(row)

    def _build_brightness_row(self):
        row = QHBoxLayout()
        row.addWidget(QLabel("☀"))
        self._brightness_slider = QSlider(Qt.Horizontal)
        self._brightness_slider.setRange(0, 100)
        self._brightness_slider.valueChanged.connect(self._on_brightness_changed)
        row.addWidget(self._brightness_slider, 1)
        self._brightness_label = QLabel("—")
        self._brightness_label.setFixedWidth(44)
        self._brightness_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(self._brightness_label)
        self._body_lay.addLayout(row)

    def _build_hdmi_row(self):
        row = QHBoxLayout()
        row.addWidget(QLabel("HDMI"))
        self._hdmi_btns = {}
        for i in range(1, 5):
            b = QPushButton(str(i))
            b.setFixedHeight(24)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(
                lambda _=False, n=i: asyncio.create_task(
                    self.controller.sync_set_hdmi_input(n)))
            row.addWidget(b)
            self._hdmi_btns[i] = b
        row.addStretch(1)
        self._body_lay.addLayout(row)

    def _toggle_open(self):
        self._expanded = not self._expanded
        self._body.setVisible(self._expanded)
        self._expand_btn.setText(("▾" if self._expanded else "▸") + " SYNC")

    def _on_toggle(self):
        if self.controller.sync_is_on():
            asyncio.create_task(self.controller.sync_off())
        else:
            asyncio.create_task(self.controller.sync_on())
            if not self._expanded:
                self._toggle_open()

    def _on_brightness_changed(self, v):
        self._brightness_label.setText(f"{v}%")
        if self._brightness_timer:
            self._brightness_timer.stop()
        self._brightness_timer = QTimer(self)
        self._brightness_timer.setSingleShot(True)
        self._brightness_timer.setInterval(400)
        self._brightness_timer.timeout.connect(
            lambda: asyncio.create_task(
                self.controller.sync_set_brightness(v)))
        self._brightness_timer.start()

    def _refresh_state(self):
        on = self.controller.sync_is_on()
        self._toggle_btn.setText("On" if on else "Off")
        self._toggle_btn.setObjectName("togglePillOn" if on else "togglePillOff")
        self._toggle_btn.style().unpolish(self._toggle_btn)
        self._toggle_btn.style().polish(self._toggle_btn)

        live_mode = self.controller.sync_live_mode_ui()
        for m, b in self._mode_btns.items():
            b.setProperty("active", "true" if m == live_mode else "false")
            b.style().unpolish(b)
            b.style().polish(b)

        live_lvl = self.controller.sync_live_intensity_ui()
        for l, b in self._level_btns.items():
            b.setProperty("active", "true" if l == live_lvl else "false")
            b.style().unpolish(b)
            b.style().polish(b)

        bri = self.controller.sync_live_brightness()
        self._brightness_slider.blockSignals(True)
        self._brightness_slider.setValue(bri)
        self._brightness_slider.blockSignals(False)
        self._brightness_label.setText(f"{bri}%")

        live_hdmi = self.controller.sync_live_hdmi()
        for i, b in self._hdmi_btns.items():
            b.setProperty("active", "true" if live_hdmi == f"input{i}" else "false")
            b.style().unpolish(b)
            b.style().polish(b)
