from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from ..icons import icon_widget
from ..utils import is_card_stale, time_ago


class Sparkline(QWidget):
    def __init__(self, history, color="#8b5cf6", parent=None):
        super().__init__(parent)
        self.history = [float(x) for x in history if x is not None]
        self.color = color
        self.setMinimumHeight(60)
        self.setMinimumWidth(200)
        self.setStyleSheet("background: transparent;")

    def paintEvent(self, _):
        if len(self.history) < 2:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        lo, hi = min(self.history), max(self.history)
        rng = hi - lo if hi > lo else 1.0
        path = QPainterPath()
        for i, v in enumerate(self.history):
            x = i * w / (len(self.history) - 1)
            y = h - ((v - lo) / rng) * (h - 6) - 3
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        p.setPen(QPen(QColor(self.color), 2))
        p.drawPath(path)


class CardDetailDialog(QDialog):
    def __init__(self, card, parent=None):
        super().__init__(parent)
        self.card = card
        self.setWindowTitle(card.get("title") or card.get("id", "Card"))
        self.setMinimumWidth(420)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        available = self.card.get("available", True)
        color = self.card.get("color")

        header = QHBoxLayout()
        header.addWidget(icon_widget(self.card.get("icon"), 24))
        title = QLabel(self.card.get("title") or self.card.get("id", "?"))
        style = "font-size: 1.15em; font-weight: 700;"
        if color:
            style += f" color: {color};"
        title.setStyleSheet(style)
        header.addWidget(title, 1)
        if not available:
            warn = QLabel("OFFLINE")
            warn.setStyleSheet("color: #e74c3c; font-weight: 700;")
            header.addWidget(warn)
        root.addLayout(header)

        if not available:
            root.addWidget(QLabel("No data available for this card."))
            if self.card.get("error"):
                err = QLabel(str(self.card["error"]))
                err.setObjectName("detailValue")
                root.addWidget(err)
            self._add_close(root)
            return

        val = QLabel(str(self.card.get("value", "—")))
        style = "font-size: 2.1em; font-weight: 700;"
        if color:
            style += f" color: {color};"
        val.setStyleSheet(style)
        root.addWidget(val)

        if self.card.get("last_updated"):
            stale = is_card_stale(self.card)
            upd = QLabel(f"Updated {time_ago(self.card['last_updated'])}"
                         + ("  ⚠️" if stale else ""))
            upd.setObjectName("detailMuted")
            if stale:
                upd.setStyleSheet("color: #f39c12; font-weight: 600;")
            root.addWidget(upd)

        if self.card.get("details"):
            root.addWidget(QLabel(str(self.card["details"])))

        hist = self.card.get("history")
        if self.card.get("chart") and isinstance(hist, list) and len(hist) > 1:
            root.addWidget(Sparkline(hist, color or "#8b5cf6"))
        elif self.card.get("chart"):
            root.addWidget(QLabel("No history data yet."))

        meta = []
        if self.card.get("group"):  meta.append(("group", self.card["group"]))
        if self.card.get("format"): meta.append(("format", self.card["format"]))
        if self.card.get("id"):     meta.append(("id", self.card["id"]))
        if meta:
            root.addWidget(QLabel("Details"))
            for k, v in meta:
                row = QHBoxLayout()
                kl = QLabel(k); kl.setObjectName("detailMuted")
                vl = QLabel(str(v)); vl.setObjectName("detailValue")
                row.addWidget(kl); row.addStretch(1); row.addWidget(vl)
                root.addLayout(row)

        self._add_close(root)

    def _add_close(self, root):
        row = QHBoxLayout()
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        root.addLayout(row)
