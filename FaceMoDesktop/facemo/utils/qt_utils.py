# facemo/utils/qt_utils.py
from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtGui import QScreen

def center_window(win: QWidget) -> None:
    screen: QScreen = QApplication.primaryScreen()
    if not screen:
        return
    geo = screen.availableGeometry()
    x = geo.x() + (geo.width() - win.width()) // 2
    y = geo.y() + (geo.height() - win.height()) // 2
    win.move(x, y)
