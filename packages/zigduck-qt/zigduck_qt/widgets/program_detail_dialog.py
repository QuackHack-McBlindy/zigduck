from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)


class ProgramDetailDialog(QDialog):
    """Display the metadata for a selected EPG program."""

    def __init__(self, program, parent=None):
        super().__init__(parent)
        self.program = program
        title = str(program.get("title") or "Program details")
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        self.resize(520, 320)
        self._build()

    @staticmethod
    def _format_datetime(value):
        if value is None:
            return "Unknown"
        return value.astimezone().strftime("%a, %d %b %Y · %H:%M")

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        title = QLabel(str(self.program.get("title") or "Untitled program"))
        title.setWordWrap(True)
        title.setTextInteractionFlags(Qt.TextSelectableByMouse)
        title.setStyleSheet("font-size: 1.2em; font-weight: 700;")
        root.addWidget(title)

        channel = QLabel(str(self.program.get("channel_name") or "Unknown channel"))
        channel.setObjectName("detailMuted")
        root.addWidget(channel)

        start = self._format_datetime(self.program.get("_start"))
        stop = self._format_datetime(self.program.get("_stop"))
        time_label = QLabel(f"{start} – {stop}")
        time_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        time_label.setObjectName("detailValue")
        root.addWidget(time_label)

        separator = QLabel("Description")
        separator.setStyleSheet("font-weight: 600;")
        root.addWidget(separator)

        description_text = str(self.program.get("description") or "").strip()
        description = QLabel(
            description_text if description_text else "No description available."
        )
        description.setWordWrap(True)
        description.setTextInteractionFlags(Qt.TextSelectableByMouse)
        description.setObjectName("detailValue")
        description.setMinimumHeight(60)
        root.addWidget(description, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        root.addLayout(buttons)
