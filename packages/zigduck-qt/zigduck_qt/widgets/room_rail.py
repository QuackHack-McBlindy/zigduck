from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton

from ..utils import ROOM_EMOJI


class RoomStrip(QFrame):
    room_selected = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("roomStrip")
        self.setFixedHeight(60)

        self._selected: str | None = None
        self._buttons: dict[str | None, QPushButton] = {}

        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(16, 10, 16, 10)
        self._row.setSpacing(8)

    def set_rooms(self, rooms: list[str], devices: list[dict], states: dict) -> None:
        while self._row.count():
            item = self._row.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        self._buttons = {}

        self._add_icon_button(None, "🏠", "All rooms")

        seen: set[str] = set()
        for room in rooms:
            if not room or room in seen:
                continue
            seen.add(room)
            emoji = ROOM_EMOJI.get(room, "🏠")
            self._add_icon_button(room, emoji, room.capitalize())

        if not seen:
            hint = QLabel("no rooms yet")
            hint.setObjectName("emptyHint")
            hint.setStyleSheet(
                "padding: 0 8px; font-style: italic; opacity: 0.5;")
            self._row.addWidget(hint)

        self._row.addStretch(1)
        self._apply_selection()

    def _add_icon_button(self, room, emoji, tooltip):
        btn = QPushButton(emoji)
        btn.setObjectName("roomIcon")
        btn.setFixedSize(40, 40)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip(tooltip)
        btn.clicked.connect(lambda _=False, r=room: self._select(r))
        self._row.addWidget(btn)
        self._buttons[room] = btn

    def _select(self, room):
        self._selected = room
        self._apply_selection()
        self.room_selected.emit(room)

    def _apply_selection(self):
        for room, btn in self._buttons.items():
            btn.setProperty("selected", "true" if room == self._selected else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def current_room(self):
        return self._selected
