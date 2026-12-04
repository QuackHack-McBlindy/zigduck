import asyncio

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)


class AlarmsView(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self._build()
        controller.alarms_changed.connect(lambda _: self._refresh())
        controller.timers_changed.connect(lambda _: self._refresh())

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)

        self._inner = QWidget()
        self._inner_lay = QVBoxLayout(self._inner)
        self._inner_lay.setContentsMargins(0, 0, 0, 0)
        self._inner_lay.setSpacing(6)
        scroll.setWidget(self._inner)
        lay.addWidget(scroll)

        self._refresh()

    def _refresh(self):
        while self._inner_lay.count():
            item = self._inner_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self._inner_lay.addWidget(self._header("ALARMS"))
        if not self.controller.alarms:
            self._inner_lay.addWidget(self._hint("No alarms."))
        else:
            for a in self.controller.alarms:
                self._inner_lay.addWidget(self._alarm_row(a))

        self._inner_lay.addWidget(self._header("TIMERS"))
        if not self.controller.timers:
            self._inner_lay.addWidget(self._hint("No timers."))
        else:
            for t in self.controller.timers:
                self._inner_lay.addWidget(self._timer_row(t))

        self._inner_lay.addStretch(1)

    def _header(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("sectionLabel")
        return lbl

    def _hint(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("emptyHint")
        return lbl

    def _row(self):
        row = QFrame()
        row.setObjectName("controlRow")
        h = QHBoxLayout(row)
        h.setContentsMargins(10, 8, 10, 8)
        h.setSpacing(8)
        return row, h

    def _alarm_row(self, alarm):
        row, h = self._row()
        h.addWidget(QLabel("⏰"))
        hh = str(alarm.get("hour", 0)).zfill(2)
        mm = str(alarm.get("minute", 0)).zfill(2)
        t = QLabel(f"{hh}:{mm}")
        t.setObjectName("alarmTime")
        h.addWidget(t)
        name = QLabel(str(alarm.get("name", "")))
        name.setObjectName("detailMuted")
        h.addWidget(name, 1)

        on = bool(alarm.get("enabled"))
        toggle = QPushButton("On" if on else "Off")
        toggle.setObjectName("togglePillOn" if on else "togglePillOff")
        toggle.setFixedHeight(26)
        toggle.setCursor(Qt.PointingHandCursor)
        toggle.clicked.connect(
            lambda: asyncio.create_task(self.controller.toggle_alarm(alarm)))
        h.addWidget(toggle)

        rm = QPushButton("🗑")
        rm.setObjectName("iconBtn")
        rm.setFixedSize(30, 30)
        rm.setCursor(Qt.PointingHandCursor)
        rm.clicked.connect(
            lambda: asyncio.create_task(self.controller.remove_alarm(alarm)))
        h.addWidget(rm)

        return row

    def _timer_row(self, timer):
        row, h = self._row()
        h.addWidget(QLabel("⏱"))
        name = QLabel(str(timer.get("name") or f"timer {timer.get('id', '')}"))
        name.setObjectName("alarmTime")
        h.addWidget(name, 1)

        rm = QPushButton("🗑")
        rm.setObjectName("iconBtn")
        rm.setFixedSize(30, 30)
        rm.setCursor(Qt.PointingHandCursor)
        rm.clicked.connect(
            lambda: asyncio.create_task(self.controller.cancel_timer(timer)))
        h.addWidget(rm)
        return row
