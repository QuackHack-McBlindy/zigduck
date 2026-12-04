from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QPushButton, QWidget


class SceneGrid(QWidget):
    scene_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(6)

    def set_scenes(self, scenes: dict) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        names = scenes.get("names", [])
        colors = scenes.get("colors", {})
        dark = scenes.get("dark", {})

        if not names:
            empty = QLabel("No scenes. Check scenes.json.")
            empty.setObjectName("emptyHint")
            self._grid.addWidget(empty, 0, 0, 1, 2)
            return

        for i, name in enumerate(names):
            btn = self._make_scene_button(
                name, colors.get(name, []), dark.get(name, False))
            self._grid.addWidget(btn, i // 2, i % 2)

    def _make_scene_button(self, name: str, palette: list[str],
                           is_dark: bool) -> QPushButton:
        btn = QPushButton(name)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setMinimumHeight(46)
        btn.setObjectName("sceneButton")

        text_color = "#ffffff" if is_dark else "#000000"

        if not palette:
            palette = ["#000000"] if is_dark else ["#ffffff"]

        if len(palette) == 1:
            bg = f"background-color: {palette[0]};"
        else:
            # Positions MUST be in [0, 1], not percentages. Use fractions.
            n = len(palette) - 1
            stops = ", ".join(
                f"stop:{i / n:.3f} {c}"
                for i, c in enumerate(palette)
            )
            bg = (
                f"background: qlineargradient("
                f"x1:0, y1:0, x2:1, y2:0, {stops});"
            )

        btn.setStyleSheet(
            f"QPushButton {{ {bg} color: {text_color};"
            f" border: 1px solid rgba(0,0,0,0.15); border-radius: 8px;"
            f" padding: 10px; font-weight: 600; }}"
            f"QPushButton:hover {{ border: 2px solid rgba(255,255,255,0.55); }}"
        )
        btn.clicked.connect(
            lambda _=False, n=name: self.scene_selected.emit(n))
        return btn
