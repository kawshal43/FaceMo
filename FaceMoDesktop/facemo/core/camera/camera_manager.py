# facemo/core/camera/camera_manager.py
from __future__ import annotations

from dataclasses import dataclass
from typing import List
import cv2


@dataclass(frozen=True)
class CameraInfo:
    index: int
    name: str


class CameraManager:
    def __init__(self, max_index_probe: int = 10):
        self.max_index_probe = int(max_index_probe)

    def list_cameras(self) -> List[CameraInfo]:
        cams: List[CameraInfo] = []

        for i in range(self.max_index_probe + 1):
            cap = None
            try:
                backend = cv2.CAP_DSHOW if hasattr(cv2, "CAP_DSHOW") else 0
                cap = cv2.VideoCapture(i, backend)
                if not cap.isOpened():
                    cap.release()
                    cap = cv2.VideoCapture(i)

                if cap.isOpened():
                    cams.append(CameraInfo(index=i, name=f"Camera {i}"))
            except Exception:
                pass
            finally:
                try:
                    if cap is not None:
                        cap.release()
                except Exception:
                    pass

        return cams
