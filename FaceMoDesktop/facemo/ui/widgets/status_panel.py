# facemo/ui/widgets/status_panel.py
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QHBoxLayout, QVBoxLayout, QWidget


class Dot(QWidget):
    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self._color = color
        self.setFixedSize(10, 10)

    def set_color(self, color: str) -> None:
        self._color = color
        self.update()

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter, QBrush
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setBrush(QBrush(Qt.transparent))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(self._color))
        p.drawEllipse(0, 0, 10, 10)


class StatusPanel(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")

        title = QLabel("Status")
        title.setObjectName("SectionTitle")

        row = QHBoxLayout()
        row.setSpacing(18)

        row.addWidget(QLabel("Connection Status"))

        self.connected_dot = Dot("#9CA3AF")
        self.disconnected_dot = Dot("#DC2626")

        row.addSpacing(10)

        row.addWidget(QLabel("Connected"))
        row.addWidget(self.connected_dot)
        row.addSpacing(16)
        row.addWidget(QLabel("Disconnected"))
        row.addWidget(self.disconnected_dot)
        row.addStretch(1)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(title)
        lay.addLayout(row)

        self.set_connected(False)

    def set_connected(self, connected: bool) -> None:
        if connected:
            self.connected_dot.set_color("#16A34A")
            self.disconnected_dot.set_color("#9CA3AF")
        else:
            self.connected_dot.set_color("#9CA3AF")
            self.disconnected_dot.set_color("#DC2626")
