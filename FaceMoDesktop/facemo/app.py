# facemo/app.py
import sys
from PySide6.QtWidgets import QApplication

from facemo.ui import MainWindow
from facemo.logging_setup import setup_logging

def main():
    setup_logging()
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
