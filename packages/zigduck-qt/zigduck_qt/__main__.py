import asyncio
import sys

from PySide6.QtWidgets import QApplication
import PySide6.QtSvg 

from qasync import QEventLoop

from .app import ZigduckApp


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Zigduck")
    app.setDesktopFileName("zigduck-qt")
    app.setApplicationDisplayName("Zigduck")
    app.setOrganizationName("zigduck")

    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)

    zapp = ZigduckApp()
    zapp.show()

    with loop:
        loop.run_forever()


if __name__ == "__main__":
    main()
