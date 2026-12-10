from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from ..icons import icon_widget
from ..utils import time_ago


class CardsPanel(QFrame):
    card_clicked = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("rightPanelSection")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        header = QHBoxLayout()
        title = QLabel("CARDS")
        title.setObjectName("sectionLabel")
        header.addWidget(title)
        header.addStretch(1)
        root.addLayout(header)

        self._list = QVBoxLayout()
        self._list.setSpacing(4)
        root.addLayout(self._list)

    def set_cards(self, cards: list) -> None:
        while self._list.count():
            item = self._list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not cards:
            hint = QLabel("No cards configured.")
            hint.setObjectName("emptyHint")
            self._list.addWidget(hint)
            return

        for c in cards:
            self._list.addWidget(self._card_row(c))

    def _card_row(self, card: dict) -> QWidget:
        available = card.get("available", True)
        w = QFrame()
        w.setObjectName("cardRow")
        w.setCursor(Qt.PointingHandCursor)
        w.setAttribute(Qt.WA_Hover, True)

        row = QHBoxLayout(w)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(8)

        row.addWidget(icon_widget(card.get("icon"), 16))

        name = QLabel(card.get("title") or card.get("id", "?"))
        name.setObjectName("cardRowTitle")
        if card.get("color"):
            name.setStyleSheet(f"color: {card['color']}; font-weight: 600;")
        row.addWidget(name, 1)

        if available:
            val = QLabel(str(card.get("value", "—")))
            val.setObjectName("cardRowValue")
            row.addWidget(val)
        else:
            warn = QLabel("⚠️")
            row.addWidget(warn)

        w.mousePressEvent = lambda e, c=card: self._on_click(e, c)
        return w

    def _on_click(self, e, card):
        if e.button() == Qt.LeftButton:
            self.card_clicked.emit(card)
