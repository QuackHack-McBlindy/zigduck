from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton

from ..icons import ICONS_DIR
from ..utils import ROOM_EMOJI



ROOM_TEXT_FALLBACK = {
    "livingroom": "LR", "kitchen": "K", "bedroom": "B",
    "tv-area": "TV", "hallway": "H", "wc": "WC", "other": "·",
}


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

    def set_rooms(self, rooms, devices, states, room_meta=None):
        room_meta = room_meta or {}

        while self._row.count():
            item = self._row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self._buttons = {}
        self._add_icon_button(None, None, "🏠", "All rooms")

        seen: set[str] = set()
        for room in rooms:
            if not room or room in seen:
                continue
            seen.add(room)
            icon_name = (room_meta.get(room) or {}).get("icon")
            emoji = ROOM_EMOJI.get(room, "🏠")
            self._add_icon_button(room, icon_name, emoji, room.capitalize())

        if not seen:
            hint = QLabel("no rooms yet")
            hint.setObjectName("emptyHint")
            hint.setStyleSheet(
                "padding: 0 8px; font-style: italic; opacity: 0.6;")
            self._row.addWidget(hint)

        self._row.addStretch(1)
        self._apply_selection()

    def _add_icon_button(self, room, icon_name, emoji, tooltip):
        btn = QPushButton()
        btn.setObjectName("roomIcon")
        btn.setFixedSize(40, 40)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip(tooltip)

        used_icon = False
        if icon_name:
            key = str(icon_name).replace("mdi:", "")
            for cand in (
                ICONS_DIR / "mdi" / f"{key}-symbolic.png",
                ICONS_DIR / "mdi" / f"{key}.png",
                ICONS_DIR / "mdi" / f"{key}-symbolic.svg",
                ICONS_DIR / "mdi" / f"{key}.svg",
            ):
                if not cand.exists():
                    continue
                ico = QIcon(str(cand))
                if ico.isNull():
                    continue
                if ico.pixmap(22, 22).isNull():
                    continue
                btn.setIcon(ico)
                btn.setIconSize(QSize(22, 22))
                used_icon = True
                break

        if not used_icon:
            if room is None:
                btn.setText("ALL")
            else:
                btn.setText(ROOM_TEXT_FALLBACK.get(room, emoji[:2].upper()))
            btn.setStyleSheet("font-weight: 700; font-size: 12px;")

        btn.clicked.connect(lambda _=False, r=room: self._select(r))
        self._row.addWidget(btn)
        self._buttons[room] = btn

    def _select(self, room):
        self._selected = room
        self._apply_selection()
        self.room_selected.emit(room)

    def _apply_selection(self):
        for room, btn in self._buttons.items():
            btn.setProperty("selected",
                            "true" if room == self._selected else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def current_room(self):
        return self._selected
