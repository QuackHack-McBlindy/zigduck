from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)


class ChatView(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self._build()
        controller.chat_updated.connect(self._on_updated)

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.NoFrame)

        self._inner = QWidget()
        self._inner_lay = QVBoxLayout(self._inner)
        self._inner_lay.setContentsMargins(4, 4, 4, 4)
        self._inner_lay.setSpacing(6)
        self._inner_lay.addStretch(1)
        self._scroll.setWidget(self._inner)
        lay.addWidget(self._scroll)

    def _on_updated(self, messages):
        while self._inner_lay.count() > 1:
            item = self._inner_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for m in messages:
            self._inner_lay.insertWidget(
                self._inner_lay.count() - 1, self._bubble(m))

        QTimer.singleShot(50, self._scroll_to_bottom)

    def _scroll_to_bottom(self):
        bar = self._scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _bubble(self, msg):
        is_user = msg["role"] == "user"
        wrap = QWidget()
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)

        if not is_user and (msg.get("command") or msg.get("ms") is not None):
            meta = QHBoxLayout()
            meta.setSpacing(8)
            if msg.get("ms") is not None:
                lbl = QLabel(f"{msg['ms']:.1f} ms")
                lbl.setObjectName("chatMeta")
                meta.addWidget(lbl)
            if msg.get("command"):
                cmd = QLabel(msg["command"])
                cmd.setObjectName("chatCommand")
                meta.addWidget(cmd, 1)
            else:
                meta.addStretch(1)
            v.addLayout(meta)

        row = QHBoxLayout()
        row.setSpacing(0)
        if is_user:
            row.addStretch(1)

        bubble = QLabel(msg["text"])
        bubble.setWordWrap(True)
        bubble.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bubble.setObjectName("chatUser" if is_user else "chatBot")
        bubble.setMaximumWidth(320)
        row.addWidget(bubble)

        if not is_user:
            row.addStretch(1)
        v.addLayout(row)
        return wrap
