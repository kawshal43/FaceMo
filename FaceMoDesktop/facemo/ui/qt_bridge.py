# facemo/ui/qt_bridge.py
from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class UiBridge(QObject):
    """
    Thread-safe bridge:
    Engine thread emits signals -> Qt delivers to UI thread safely.
    """
    preview_packet = Signal(object)  # FramePacket
    debug_points = Signal(object)    # list[(x,y)]
    channels = Signal(object)        # dict[str, float]
    connected = Signal(bool)         # bool
    toast = Signal(str)              # message
