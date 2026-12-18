import asyncio

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QInputDialog, QLabel, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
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

        self._inner_lay.addWidget(
            self._section_header("ALARMS", self._add_alarm))
        if not self.controller.alarms:
            self._inner_lay.addWidget(self._hint("No alarms."))
        else:
            for a in self.controller.alarms:
                self._inner_lay.addWidget(self._alarm_row(a))

        self._inner_lay.addWidget(
            self._section_header("TIMERS", self._add_timer))
        if not self.controller.timers:
            self._inner_lay.addWidget(self._hint("No timers."))
        else:
            for t in self.controller.timers:
                self._inner_lay.addWidget(self._timer_row(t))

        self._inner_lay.addStretch(1)

    def _section_header(self, title, on_add):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 4, 0, 4)
        h.setSpacing(8)
        lbl = QLabel(title)
        lbl.setObjectName("sectionLabel")
        h.addWidget(lbl)
        h.addStretch(1)
        add = QPushButton("+")
        add.setObjectName("iconBtn")
        add.setFixedSize(26, 26)
        add.setCursor(Qt.PointingHandCursor)
        add.setToolTip(f"Add {title.lower()}")
        add.clicked.connect(on_add)
        h.addWidget(add)
        return w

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

    def _add_alarm(self):
        time_str, ok = QInputDialog.getText(
            self, "New Alarm", "Time (HH:MM):", text="07:00")
        if not ok:
            return
        time_str = time_str.strip()
        if not time_str:
            return
        name, ok2 = QInputDialog.getText(
            self, "New Alarm", "Name (optional):", text="")
        if not ok2:
            name = ""
        asyncio.create_task(
            self.controller.add_alarm(time_str, name.strip()))

    def _add_timer(self):
        minutes, ok = QInputDialog.getInt(
            self, "New Timer", "Minutes:", value=5, minValue=1, maxValue=1440)
        if not ok:
            return
        name, ok2 = QInputDialog.getText(
            self, "New Timer", "Name (optional):", text="")
        if not ok2:
            name = ""
        asyncio.create_task(
            self.controller.add_timer(minutes, name.strip()))
