# facemo/ui/widgets/channels_panel.py
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QHBoxLayout, QWidget, QProgressBar


class ChannelRow(QWidget):
    def __init__(self, name: str, parent=None):
        super().__init__(parent)
        self.name = name
        self.label = QLabel(name)
        self.value = QLabel("0.000")
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(10)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        row.addWidget(self.label, 1)
        row.addWidget(self.value, 0)
        row.addWidget(self.bar, 2)

    def set_value(self, v: float) -> None:
        self.value.setText(f"{v:+.3f}")
        # map [-1..1] to [0..1] for bar
        vn = (v + 1.0) * 0.5
        vn = max(0.0, min(1.0, vn))
        self.bar.setValue(int(vn * 1000))


class ChannelsPanel(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")

        title = QLabel("Live Values")
        title.setObjectName("SectionTitle")

        self._rows: dict[str, ChannelRow] = {}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(title)

        self._container = QVBoxLayout()
        self._container.setSpacing(8)
        lay.addLayout(self._container)

    def set_channels_order(self, keys: list[str]) -> None:
        # clear existing
        while self._container.count():
            item = self._container.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        self._rows.clear()
        for k in keys:
            row = ChannelRow(k)
            self._rows[k] = row
            self._container.addWidget(row)

        self._container.addStretch(1)

    def update_channels(self, channels: dict[str, float]) -> None:
        for k, v in (channels or {}).items():
            row = self._rows.get(k)
            if row:
                row.set_value(float(v))
