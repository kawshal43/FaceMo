# facemo/core/runtime/engine.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Optional, Protocol, Any, Tuple
import threading
import time

import numpy as np

from ..camera.frame_source import FrameSource, FramePacket
from ..camera.camera_manager import CameraManager
from ..channels.compute_channels import ChannelComputer
from ..calibration.calibrator import Calibrator, CalibHints
from ..calibration.profile import CalibrationProfile
from ..net.tcp_client import TcpClient
from ..smoothing.ema import ExponentialSmoother
from .health import HealthSnapshot, EngineState


class FrameProcessor(Protocol):
    def process(self, frame_bgr: np.ndarray) -> Tuple[Dict[str, float], Optional[Any]]:
        ...


@dataclass
class EngineConfig:
    # Camera
    camera_index: int = 0
    camera_width: int = 640
    camera_height: int = 480
    camera_fps: int = 30
    mirror: bool = True

    # Network
    host: str = "127.0.0.1"
    port: int = 9000

    # Loop timing
    target_fps: int = 30          # camera/engine tick
    processor_fps: int = 15       # FaceMesh rate (key performance control)

    # Behavior
    enable_smoothing: bool = True
    smoothing_alpha: float = 0.65
    enable_calibration_normalize: bool = True

    # Reconnect policy
    reconnect: bool = True
    reconnect_min_interval_sec: float = 0.75


class Engine:
    """
    Low-end-PC optimized runtime engine:
      - camera tick: target_fps
      - FaceMesh processing: processor_fps (rate-limited)
      - UI reads latest frame (no signals from engine thread)
    """

    def __init__(
        self,
        config: EngineConfig,
        *,
        profile: Optional[CalibrationProfile] = None,
        processor: Optional[FrameProcessor] = None,
    ):
        self.cfg = config
        self.profile = profile or CalibrationProfile(name="default")
        self.processor = processor

        self.camera_manager = CameraManager()
        self.frame_source = FrameSource(
            camera_manager=self.camera_manager,
            index=self.cfg.camera_index,
            width=self.cfg.camera_width,
            height=self.cfg.camera_height,
            fps=self.cfg.camera_fps,
            mirror=self.cfg.mirror,
        )

        self.channel_computer = ChannelComputer(profile=self.profile)
        self.calibrator = Calibrator(self.profile)
        self._install_default_channel_hints()

        self.smoother = ExponentialSmoother(alpha=self.cfg.smoothing_alpha)
        self.client = TcpClient(self.cfg.host, self.cfg.port)

        self._thread: Optional[threading.Thread] = None
        self._stop_evt = threading.Event()

        self._health_lock = threading.Lock()
        self._health = HealthSnapshot(
            state=EngineState.IDLE,
            host=self.cfg.host,
            port=self.cfg.port,
            camera_index=self.cfg.camera_index,
        )

        # Callbacks (ONLY lightweight status; UI should PULL preview)
        self.on_connection_change: Optional[Callable[[bool], None]] = None

        # Latest data (for UI pull)
        self._latest_lock = threading.Lock()
        self._latest_frame: Optional[np.ndarray] = None
        self._latest_points: Any = None
        self._latest_channels: Dict[str, float] = {}

        # Processor cache
        self._last_proc_t = 0.0
        self._last_features: Dict[str, float] = {}
        self._last_points: Any = None
        self._last_channels: Dict[str, float] = {}

        # FPS calc
        self._fps_last_ms = 0
        self._fps_counter = 0
        self._fps_value = 0.0
        
        # Auto-Calib state
        self._first_face_time = 0.0
        self._auto_calib_done = False

    # ---------------- Public API ----------------
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and not self._stop_evt.is_set()

    def start(self) -> bool:
        if self.is_running():
            return True

        self._stop_evt.clear()
        self._set_state(EngineState.STARTING)

        try:
            self.frame_source.start()
        except Exception as e:
            self._set_error(f"Camera start failed: {e}")
            return False

        ok = self.client.connect()
        self._set_connected(ok)

        self._thread = threading.Thread(target=self._run_loop, name="FaceMoEngine", daemon=True)
        self._thread.start()

        with self._health_lock:
            self._health.started_ms = int(time.time() * 1000)

        self._set_state(EngineState.LIVE)
        return True

    def stop(self) -> None:
        if not self.is_running():
            self.client.disconnect()
            self.frame_source.stop()
            self._set_state(EngineState.IDLE)
            return

        self._set_state(EngineState.STOPPING)
        self._stop_evt.set()

        t = self._thread
        if t and t.is_alive():
            t.join(timeout=2.0)

        self._thread = None

        self.client.disconnect()
        self.frame_source.stop()

        self._set_connected(False)
        self._set_state(EngineState.IDLE)

        with self._latest_lock:
            self._latest_frame = None
            self._latest_points = None
            self._latest_channels = {}

    def get_health(self) -> HealthSnapshot:
        with self._health_lock:
            h = self._health
            return HealthSnapshot(
                state=h.state,
                last_error=h.last_error,
                started_ms=h.started_ms,
                last_frame_ms=h.last_frame_ms,
                last_send_ms=h.last_send_ms,
                fps=h.fps,
                frames_processed=h.frames_processed,
                frames_sent=h.frames_sent,
                frames_dropped=h.frames_dropped,
                connected=h.connected,
                host=h.host,
                port=h.port,
                camera_index=h.camera_index,
                camera_w=h.camera_w,
                camera_h=h.camera_h,
                extra=dict(h.extra),
            )

    # UI pull methods
    def get_latest_preview(self) -> tuple[Optional[np.ndarray], Any]:
        # Decoupled preview: Read directly from frame source for 30fps smoothness
        # regardless of how fast the tracking loop is running.
        pkt = self.frame_source.read_latest()
        frame = pkt.frame_bgr if pkt else None

        with self._latest_lock:
            # Return latest frame (fresh) + latest points (from tracking loop)
            return frame, self._latest_points

    def get_latest_channels(self) -> Dict[str, float]:
        with self._latest_lock:
            return dict(self._latest_channels)

    def trigger_recalibration(self) -> None:
        """Resets the auto-calibration flow, forcing a new 2-second neutral capture."""
        self._first_face_time = 0.0
        self._auto_calib_done = False

    # ---------------- Calibration helpers ----------------
    def _install_default_channel_hints(self) -> None:
        hints = {
            "headYaw": CalibHints("signed"),
            "headPitch": CalibHints("signed"),
            "eyeLookLR": CalibHints("signed"),
            "eyeLookUD": CalibHints("signed"),
            "blink_L": CalibHints("unsigned"),
            "blink_R": CalibHints("unsigned"),
            "jawOpen": CalibHints("unsigned"),
            "jawLR": CalibHints("signed"),
            "browUp_L": CalibHints("unsigned"),
            "browUp_R": CalibHints("unsigned"),
            "smile_L": CalibHints("unsigned"),
            "smile_R": CalibHints("unsigned"),
            "upperLipUp": CalibHints("unsigned"),
            "lowerLipDown": CalibHints("unsigned"),
            "chin01": CalibHints("unsigned"),
            "chin02": CalibHints("unsigned"),
            "noseLift": CalibHints("unsigned"),
            "lidLower_L": CalibHints("unsigned"),
            "lidLower_R": CalibHints("unsigned"),
        }
        self.calibrator.set_channel_hints(hints)

    def _set_state(self, st: EngineState) -> None:
        with self._health_lock:
            self._health.state = st

    def _set_error(self, msg: str) -> None:
        with self._health_lock:
            self._health.mark_error(msg)

    def _set_connected(self, connected: bool) -> None:
        with self._health_lock:
            self._health.connected = bool(connected)
        if self.on_connection_change:
            try:
                self.on_connection_change(bool(connected))
            except Exception:
                pass

    # ---------------- Loop ----------------
    def _run_loop(self) -> None:
        target_dt = 1.0 / max(1, int(self.cfg.target_fps))
        proc_dt = 1.0 / max(1, int(self.cfg.processor_fps))

        while not self._stop_evt.is_set():
            t0 = time.time()

            pkt = self.frame_source.read_latest()
            if pkt is None:
                time.sleep(0.005)
                continue

            # Store latest frame for UI preview (NO COPY for speed)
            with self._latest_lock:
                self._latest_frame = pkt.frame_bgr

            # ---- Rate-limited tracking ----
            now = time.time()
            do_proc = self.processor is not None and (now - self._last_proc_t) >= proc_dt

            if do_proc:
                self._last_proc_t = now
                try:
                    features, points = self.processor.process(pkt.frame_bgr)
                except Exception as e:
                    self._set_error(f"Processor error: {e}")
                    time.sleep(0.01)
                    continue

                self._last_features = features or {}
                self._last_points = points
                
                # --- Auto Calibration (Zero Pose on first capture) ---
                if features:
                    if self._first_face_time == 0.0:
                        self._first_face_time = now
                        self.calibrator.begin_neutral()
                    elif not self._auto_calib_done:
                        if now - self._first_face_time > 2.0: # 2 seconds to settle
                            self.calibrator.end_neutral()
                            self._auto_calib_done = True
                
                # Update points for UI overlay (optional)
                with self._latest_lock:
                    self._latest_points = points

                # Features -> Channels
                channels = self.channel_computer.compute(self._last_features)

                # Calibration feed (optional)
                try:
                    self.calibrator.feed(features=self._last_features, channels=channels)
                except Exception:
                    pass

                if self.cfg.enable_calibration_normalize:
                    try:
                        channels = self.calibrator.normalize_all(channels)
                    except Exception:
                        pass

                if self.cfg.enable_smoothing:
                    try:
                        channels = self.smoother.apply(channels)
                    except Exception:
                        pass

                self._last_channels = channels
                with self._latest_lock:
                    self._latest_channels = channels

            # ---- Networking (send latest channels; if no face yet -> send empty/zeros) ----
            if self.cfg.reconnect:
                ok = self.client.reconnect_if_needed(min_interval_sec=self.cfg.reconnect_min_interval_sec)
                self._set_connected(ok)

            send_channels = self._last_channels or {}
            sent_ok = self.client.send_frame(
                frame_index=pkt.frame_index,
                fps=float(self.cfg.processor_fps),
                channels=send_channels,
                ts_ms=pkt.ts_ms,
                meta={"camera_index": self.cfg.camera_index},
            )

            self._update_health(pkt, sent_ok)

            # pacing
            dt = time.time() - t0
            sleep_dt = target_dt - dt
            if sleep_dt > 0:
                time.sleep(sleep_dt)

    def _update_health(self, pkt: FramePacket, sent_ok: bool) -> None:
        now_ms = int(time.time() * 1000)

        if self._fps_last_ms == 0:
            self._fps_last_ms = now_ms
            self._fps_counter = 0
        self._fps_counter += 1
        span = now_ms - self._fps_last_ms
        if span >= 500:
            self._fps_value = (self._fps_counter * 1000.0) / max(1.0, span)
            self._fps_last_ms = now_ms
            self._fps_counter = 0

        with self._health_lock:
            self._health.last_frame_ms = pkt.ts_ms
            self._health.fps = float(self._fps_value)
            self._health.frames_processed += 1

            self._health.camera_index = self.cfg.camera_index
            self._health.camera_w = pkt.size[0]
            self._health.camera_h = pkt.size[1]

            if sent_ok:
                self._health.frames_sent += 1
                self._health.last_send_ms = self.client.stats.last_send_ms
            else:
                self._health.frames_dropped += 1
                if self.client.stats.last_error:
                    self._health.extra["net_error"] = self.client.stats.last_error
