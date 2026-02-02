# facemo/ui/main_window.py
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel

from facemo.core.runtime.engine import Engine, EngineConfig
from facemo.core.tracker.mediapipe_tracker import MediaPipeFaceMeshProcessor
from facemo.core.calibration.profile import CalibrationProfile

from .widgets.setup_panel import SetupPanel
from .widgets.status_panel import StatusPanel
from .widgets.preview_widget import PreviewWidget
from .widgets.toast import ToastOverlay
from .theme.style import load_stylesheet
from .qt_bridge import UiBridge


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Face Cap")
        self.resize(1200, 720)
        self.setStyleSheet(load_stylesheet())

        root = QWidget()
        self.setCentralWidget(root)

        title = QLabel("Face Cap")
        title.setObjectName("Title")

        self.setup_panel = SetupPanel()
        self.status_panel = StatusPanel()
        self.preview = PreviewWidget()

        left_col = QVBoxLayout()
        left_col.setSpacing(14)
        left_col.addWidget(self.setup_panel)
        left_col.addWidget(self.status_panel)
        left_col.addStretch(1)

        right_col = QVBoxLayout()
        right_col.addWidget(self.preview, 1)

        body = QHBoxLayout()
        body.setSpacing(14)
        body.addLayout(left_col, 1)
        body.addLayout(right_col, 2)

        main = QVBoxLayout(root)
        main.setContentsMargins(16, 14, 16, 16)
        main.setSpacing(12)
        main.addWidget(title)
        main.addLayout(body, 1)

        self.toast = ToastOverlay(self)

        self.bridge = UiBridge()
        self.bridge.connected.connect(self.status_panel.set_connected)
        self.bridge.toast.connect(lambda msg: self.toast.show_toast(msg))

        self.engine: Engine | None = None
        self.processor: MediaPipeFaceMeshProcessor | None = None

        self._load_cameras()

        self.setup_panel.start_clicked.connect(self._start)
        self.setup_panel.stop_clicked.connect(self._stop)
        self.setup_panel.recalib_clicked.connect(self._recalibrate)

        # ✅ FAST MODE: UI preview at 30fps
        self.ui_timer = QTimer(self)
        self.ui_timer.setInterval(33)  # ~30 fps
        self.ui_timer.timeout.connect(self._pull_preview)
        self.ui_timer.start()

        # ✅ overlay ON by default for visibility
        self.enable_overlay = True

    def _load_cameras(self):
        from facemo.core.camera.camera_manager import CameraManager
        cm = CameraManager(max_index_probe=10)
        cams = cm.list_cameras()
        items = [(c.index, c.name) for c in cams] or [(0, "Camera 0")]
        self.setup_panel.set_cameras(items)

    def _start(self, host: str, port: int, camera_index: int):
        if self.engine and self.engine.is_running():
            return

        try:
            # MediaPipe settings tuned for speed
            self.processor = MediaPipeFaceMeshProcessor(
                refine_landmarks=True,  # Required for Iris/Gaze
                enable_iris=True,       # Enable Gaze features
                max_faces=1,
                detection_confidence=0.6,
                tracking_confidence=0.6,
            )

            profile = CalibrationProfile(name="default")

            # ✅ FAST MODE defaults for “any PC”
            cfg = EngineConfig(
                host=host,
                port=port,
                camera_index=camera_index,

                # Lower res = huge speed win
                camera_width=480,
                camera_height=360,
                camera_fps=30,

                # Engine tick
                target_fps=30,

                # FaceMesh rate (key). 30 is standard.
                processor_fps=30,
            )

            self.engine = Engine(cfg, profile=profile, processor=self.processor)
            self.engine.on_connection_change = lambda ok: self.bridge.connected.emit(bool(ok))

            ok = self.engine.start()
            self.setup_panel.set_running(True)
            self.bridge.toast.emit("Started" if ok else "Started (not connected)")

        except Exception as e:
            self.bridge.toast.emit(f"Start error: {e}")
            self.setup_panel.set_running(False)

            try:
                if self.engine:
                    self.engine.stop()
            except Exception:
                pass
            self.engine = None

            try:
                if self.processor:
                    self.processor.close()
            except Exception:
                pass
            self.processor = None

    def _recalibrate(self):
        if self.engine and self.engine.is_running():
            self.engine.trigger_recalibration()
            self.bridge.toast.emit("Recalibrating... Sit Still (2s)")

    def _stop(self):
        try:
            if self.engine:
                self.engine.stop()
        except Exception:
            pass

        try:
            if self.processor:
                self.processor.close()
        except Exception:
            pass

        self.engine = None
        self.processor = None

        self.preview.set_points([])
        self.status_panel.set_connected(False)
        self.setup_panel.set_running(False)
        self.bridge.toast.emit("Stopped")

    def _pull_preview(self):
        if not self.engine or not self.engine.is_running():
            return

        frame, points = self.engine.get_latest_preview()
        if frame is not None:
            self.preview.set_frame_bgr(frame)

        # Overlay OFF by default (turn on only if user needs)
        if self.enable_overlay:
            self.preview.set_points(points if points else [])
        else:
            self.preview.set_points([])

        # Draw Stats overlay
        if self.engine:
            start_ms = self.engine.get_health().started_ms
            # Only show stats if running
            if start_ms > 0:
                ch = self.engine.get_latest_channels()
                lines = [
                    f"Smile L: {ch.get('smile_L', 0):.2f}",
                    f"Smile R: {ch.get('smile_R', 0):.2f}",
                    f"Brow L: {ch.get('browUp_L', 0):.2f}",
                    f"Brow R: {ch.get('browUp_R', 0):.2f}",
                ]
                self.preview.set_stats(lines)

    def closeEvent(self, event):
        try:
            self._stop()
        except Exception:
            pass
        super().closeEvent(event)
