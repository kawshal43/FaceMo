# facemo/ui/widgets/preview_widget.py
from __future__ import annotations

from typing import Optional, List, Tuple
import numpy as np

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap, QPainter, QPen
from PySide6.QtWidgets import QFrame


class PreviewWidget(QFrame):
    """
    Ultra-fast preview widget:
    - Uses QImage.Format_BGR888 (no cv2.cvtColor)
    - Uses FastTransformation scaling (much faster)
    - No antialias
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("PreviewFrame")
        self._pix: Optional[QPixmap] = None
        self._points: List[Tuple[int, int]] = []
        self._src_w = 0
        self._src_h = 0

        # Optional: turn off background erase (reduces flicker)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)

    def set_frame_bgr(self, frame_bgr: np.ndarray) -> None:
        if frame_bgr is None or frame_bgr.size == 0:
            self._pix = None
            self._src_w = 0
            self._src_h = 0
            self.update()
            return

        frame_bgr = np.ascontiguousarray(frame_bgr)
        h, w = frame_bgr.shape[:2]
        self._src_w, self._src_h = w, h

        # Copy is required to detach from numpy memory safely
        qimg = QImage(frame_bgr.data, w, h, w * 3, QImage.Format_BGR888).copy()
        self._pix = QPixmap.fromImage(qimg)
        self.update()

    def set_points(self, pts: Optional[List[Tuple[int, int]]]) -> None:
        # Points overlay is expensive; keep but you can disable from main_window
        self._points = pts or []
        self.update()

    def set_stats(self, stats: List[str]) -> None:
        self._stats = stats
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)

        p = QPainter(self)
        # FAST: no antialias
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)

        if self._pix is None:
            p.setPen(Qt.white)
            p.drawText(self.rect(), Qt.AlignCenter, "Camera")
            return

        target = self.rect()
        pix = self._pix.scaled(target.size(), Qt.KeepAspectRatio, Qt.FastTransformation)

        x = (target.width() - pix.width()) // 2
        y = (target.height() - pix.height()) // 2
        p.drawPixmap(x, y, pix)

        if not self._points or self._src_w <= 0 or self._src_h <= 0:
            return

        # Optimization: use drawPoints with a list of QPoint
        from PySide6.QtCore import QPoint
        if self._points:
            sx = pix.width() / float(self._src_w)
            sy = pix.height() / float(self._src_h)
            
            # Pre-calculate points to avoid multiple python calls inside paint
            # But here we just map them and draw at once
            qpoints = []
            for px, py in self._points:
                ox = x + int(px * sx)
                oy = y + int(py * sy)
                qpoints.append(QPoint(ox, oy))
            
            pen = QPen(Qt.white)
            pen.setWidth(2)
            p.setPen(pen)
            p.drawPoints(qpoints)

        # Draw Stats
        if hasattr(self, "_stats") and self._stats:
            p.setPen(Qt.yellow)
            font = p.font()
            font.setPointSize(12)
            font.setBold(True)
            p.setFont(font)
            
            y_off = 25
            for line in self._stats:
                p.drawText(10, y_off, line)
                y_off += 25
