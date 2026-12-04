from pathlib import Path

from PySide6.QtWidgets import QApplication

from .controller import Controller
from .widgets.main_window import MainWindow


class ZigduckApp:
    def __init__(self):
        qss = (Path(__file__).parent / "styles.qss").read_text()
        QApplication.instance().setStyleSheet(qss)

        self.controller = Controller()
        self.window = MainWindow(self.controller)

    def show(self):
        self.window.show()
        self.window.start()
