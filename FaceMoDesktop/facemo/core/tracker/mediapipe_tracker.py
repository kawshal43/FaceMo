# facemo/core/tracker/mediapipe_tracker.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Any, Tuple, List
import numpy as np
import cv2

try:
    import mediapipe as mp
except Exception as e:
    mp = None  # will raise on init

from .landmark_spec import LandmarkSpec
from .feature_extract import FeatureExtractor


@dataclass
class FaceFrameResult:
    ok: bool
    features: Dict[str, float]
    debug_points_px: Optional[List[Tuple[int, int]]] = None
    debug: Optional[Dict[str, Any]] = None
    reason: str = ""


class MediaPipeFaceMeshProcessor:
    """
    Implements Engine FrameProcessor interface:
      process(frame_bgr) -> (features, debug_points)

    - Uses MediaPipe FaceMesh
    - Extracts normalized landmark xy points
    - Produces features using FeatureExtractor
    - Produces debug overlay points in pixel coords
    """

    def __init__(
        self,
        *,
        max_faces: int = 1,
        refine_landmarks: bool = False,
        detection_confidence: float = 0.6,
        tracking_confidence: float = 0.6,
        enable_iris: bool = False,
    ):
        if mp is None:
            raise RuntimeError("mediapipe is not installed or failed to import")

        self.spec = LandmarkSpec()
        self.extractor = FeatureExtractor(spec=self.spec, enable_iris=bool(enable_iris))

        self._mp_face_mesh = mp.solutions.face_mesh
        self._mesh = self._mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=int(max_faces),
            refine_landmarks=bool(refine_landmarks),
            min_detection_confidence=float(detection_confidence),
            min_tracking_confidence=float(tracking_confidence),
        )

        # Which points to draw (subset)
        self._overlay_idx = self.spec.overlay_indices_v1()

    def close(self) -> None:
        try:
            if self._mesh is not None:
                self._mesh.close()
        except Exception:
            pass

    def process(self, frame_bgr: np.ndarray) -> Tuple[Dict[str, float], Optional[Any]]:
        """
        Engine calls this every frame.
        Returns (features, debug_points_px)
        """
        res = self.process_full(frame_bgr)
        if not res.ok:
            return {}, None
        return res.features, res.debug_points_px

    def process_full(self, frame_bgr: np.ndarray) -> FaceFrameResult:
        if frame_bgr is None or frame_bgr.size == 0:
            return FaceFrameResult(ok=False, features={}, reason="empty_frame")

        h, w = frame_bgr.shape[:2]

        # MediaPipe expects RGB
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        out = self._mesh.process(rgb)
        if not out.multi_face_landmarks:
            return FaceFrameResult(ok=False, features={}, reason="no_face")

        face = out.multi_face_landmarks[0].landmark

        # Build normalized (x,y) list
        lm_xy: List[Tuple[float, float]] = [(lm.x, lm.y) for lm in face]

        # Extract features
        features, debug = self.extractor.extract(lm_xy)

        # Build debug overlay points in pixel coords (subset only for speed)
        pts_px: List[Tuple[int, int]] = []
        try:
            # 1. Standard overlay points
            for idx in self._overlay_idx:
                if idx < len(lm_xy):
                    x, y = lm_xy[idx]
                    pts_px.append((int(x * w), int(y * h)))
            
            # 2. Iris points (468-477) if available
            if len(lm_xy) > 470:
                # Left Iris: 468..472, Right Iris: 473..477
                for idx in range(468, 478):
                    x, y = lm_xy[idx]
                    pts_px.append((int(x * w), int(y * h)))
                    
        except Exception:
            pass

        return FaceFrameResult(
            ok=True,
            features=features,
            debug_points_px=pts_px,
            debug=debug,
            reason="ok",
        )
