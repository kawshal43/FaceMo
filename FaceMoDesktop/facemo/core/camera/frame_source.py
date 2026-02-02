# facemo/core/camera/frame_source.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple
import threading
import time

import cv2
import numpy as np


@dataclass
class FramePacket:
    frame_bgr: np.ndarray
    frame_index: int
    ts_ms: int
    size: Tuple[int, int]  # (w, h)


class FrameSource:
    """
    Low-lag camera grabber:
    - Dedicated capture thread
    - Keeps only the latest frame (drops old frames)
    - Prevents OpenCV buffering from causing preview delay
    """

    def __init__(
        self,
        camera_manager,
        index: int = 0,
        width: int = 640,
        height: int = 480,
        fps: int = 30,
        mirror: bool = True,
    ):
        self.camera_manager = camera_manager
        self.index = int(index)
        self.width = int(width)
        self.height = int(height)
        self.fps = int(fps)
        self.mirror = bool(mirror)

        self._cap: Optional[cv2.VideoCapture] = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

        self._lock = threading.Lock()
        self._latest: Optional[FramePacket] = None
        self._frame_index = 0

        self._opened = False

    def start(self) -> None:
        if self._opened:
            return

        self._stop.clear()
        self._open_capture()

        self._thread = threading.Thread(target=self._grab_loop, name="CameraGrabber", daemon=True)
        self._thread.start()
        self._opened = True

    def stop(self) -> None:
        self._stop.set()
        t = self._thread
        if t and t.is_alive():
            t.join(timeout=1.0)
        self._thread = None

        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
        self._cap = None

        with self._lock:
            self._latest = None

        self._opened = False

    def read_latest(self) -> Optional[FramePacket]:
        """
        Non-blocking: returns last captured frame immediately.
        """
        with self._lock:
            return self._latest

    # ---------------- Internals ----------------

    def _open_capture(self) -> None:
        # On Windows, CAP_DSHOW is often the lowest-latency backend
        backend = cv2.CAP_DSHOW if hasattr(cv2, "CAP_DSHOW") else 0
        cap = cv2.VideoCapture(self.index, backend)

        if not cap.isOpened():
            # fallback to default backend
            cap = cv2.VideoCapture(self.index)

        if not cap.isOpened():
            raise RuntimeError(f"Camera {self.index} failed to open")

        # Try to reduce latency
        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass

        # Prefer MJPG for faster USB camera decode on many PCs
        try:
            fourcc = cv2.VideoWriter_fourcc(*"MJPG")
            cap.set(cv2.CAP_PROP_FOURCC, fourcc)
        except Exception:
            pass

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_FPS, self.fps)

        # Warm up a few frames (helps some webcams)
        for _ in range(5):
            cap.grab()

        self._cap = cap

    def _grab_loop(self) -> None:
        assert self._cap is not None
        cap = self._cap

        # Target grab rate (camera side)
        target_dt = 1.0 / max(1, self.fps)

        while not self._stop.is_set():
            t0 = time.time()

            # Use grab/retrieve to avoid decode backlog where possible
            grabbed = cap.grab()
            if not grabbed:
                time.sleep(0.01)
                continue

            ok, frame = cap.retrieve()
            if not ok or frame is None or frame.size == 0:
                time.sleep(0.005)
                continue

            if self.mirror:
                frame = cv2.flip(frame, 1)

            h, w = frame.shape[:2]
            pkt = FramePacket(
                frame_bgr=frame,
                frame_index=self._frame_index,
                ts_ms=int(time.time() * 1000),
                size=(w, h),
            )
            self._frame_index += 1

            # Keep ONLY the latest packet (drop old frames)
            with self._lock:
                self._latest = pkt

            dt = time.time() - t0
            sleep_dt = target_dt - dt
            if sleep_dt > 0:
                time.sleep(sleep_dt)
