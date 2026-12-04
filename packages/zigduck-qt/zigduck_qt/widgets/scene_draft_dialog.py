from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QPlainTextEdit,
    QPushButton, QVBoxLayout,
)


class SceneDraftDialog(QDialog):
    def __init__(self, draft, on_light_count, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New Scene Draft")
        self.resize(560, 500)
        self._draft = draft
        self._build(on_light_count)

    def _build(self, on_count):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        hint = QLabel(
            f"{on_count} light{'s' if on_count != 1 else ''} currently ON "
            f"— paste under house.zigbee.scenes"
            if on_count else "No lights are currently ON."
        )
        hint.setObjectName("detailMuted")
        root.addWidget(hint)

        editor = QPlainTextEdit()
        editor.setPlainText(self._draft)
        editor.setReadOnly(True)
        font = QFont("monospace")
        font.setStyleHint(QFont.Monospace)
        editor.setFont(font)
        root.addWidget(editor, 1)

        row = QHBoxLayout()
        row.addStretch(1)
        copy = QPushButton("📋 Copy")
        copy.clicked.connect(self._copy)
        row.addWidget(copy)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        root.addLayout(row)

    def _copy(self):
        QApplication.clipboard().setText(self._draft)
