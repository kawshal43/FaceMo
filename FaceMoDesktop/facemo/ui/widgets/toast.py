# facemo/ui/widgets/toast.py
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, QRect
from PySide6.QtWidgets import QWidget, QLabel, QFrame, QVBoxLayout


class ToastOverlay(QWidget):
    """
    Lightweight toast overlay that you can place on MainWindow.
    """
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)

        self._frame = QFrame(self)
        self._frame.setObjectName("Card")
        self._frame.setStyleSheet("QFrame#Card { background:#111827; border-radius:12px; }")

        self._label = QLabel("", self._frame)
        self._label.setStyleSheet("color:#FFFFFF; padding:10px 14px;")
        self._label.setWordWrap(True)

        lay = QVBoxLayout(self._frame)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self._label)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

        self.hide()

    def show_toast(self, text: str, ms: int = 2000) -> None:
        self._label.setText(text)
        self._frame.adjustSize()
        self._position()
        self.show()
        self._timer.start(ms)

    def _position(self) -> None:
        # top-right
        pw = self.parent().width()
        self._frame.adjustSize()
        fw = self._frame.width()
        fh = self._frame.height()
        x = pw - fw - 20
        y = 20
        self._frame.setGeometry(QRect(x, y, fw, fh))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.isVisible():
            self._position()
