# facemo/ui/widgets/setup_panel.py
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame, QLabel, QLineEdit, QComboBox, QPushButton,
    QVBoxLayout, QGridLayout, QWidget, QHBoxLayout
)


class SetupPanel(QFrame):
    start_clicked = Signal(str, int, int)  # host, port, camera_index
    stop_clicked = Signal()
    recalib_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")

        title = QLabel("Setup")
        title.setObjectName("SectionTitle")

        self.ip_edit = QLineEdit()
        self.ip_edit.setPlaceholderText("127.0.0.1")

        self.port_edit = QLineEdit()
        self.port_edit.setPlaceholderText("9000")

        self.camera_combo = QComboBox()

        self.start_btn = QPushButton("Start")
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)

        self.stop_btn.setEnabled(False)

        self.recalib_btn = QPushButton("Recalibrate (Neutral)")
        self.recalib_btn.setEnabled(False)

        self.start_btn.clicked.connect(self._on_start)
        self.stop_btn.clicked.connect(self.stop_clicked.emit)
        self.recalib_btn.clicked.connect(self.recalib_clicked.emit)

        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(14)

        form.addWidget(QLabel("Select the IP"), 0, 0)
        form.addWidget(self.ip_edit, 0, 1)

        form.addWidget(QLabel("Select the port"), 1, 0)
        form.addWidget(self.port_edit, 1, 1)

        form.addWidget(QLabel("Select the camera"), 2, 0)
        form.addWidget(self.camera_combo, 2, 1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(14)
        btn_row.addStretch(1)
        btn_row.addWidget(self.start_btn)
        btn_row.addWidget(self.stop_btn)
        btn_row.addStretch(1)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(14)
        lay.addWidget(title)
        lay.addLayout(form)
        lay.addSpacing(8)
        lay.addLayout(btn_row)
        lay.addWidget(self.recalib_btn)

    def set_cameras(self, items: list[tuple[int, str]]) -> None:
        """
        items: [(index, name), ...]
        """
        self.camera_combo.clear()
        for idx, name in items:
            self.camera_combo.addItem(name, idx)

    def set_running(self, running: bool) -> None:
        self.start_btn.setEnabled(not running)
        self.stop_btn.setEnabled(running)
        self.recalib_btn.setEnabled(running)

    def _on_start(self) -> None:
        host = self.ip_edit.text().strip() or "127.0.0.1"

        port_txt = self.port_edit.text().strip() or "9000"
        try:
            port = int(port_txt)
        except Exception:
            port = 9000

        cam_idx = self.camera_combo.currentData()
        if cam_idx is None:
            cam_idx = 0

        self.start_clicked.emit(host, port, int(cam_idx))
