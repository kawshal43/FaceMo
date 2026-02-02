# facemo/core/tracker/feature_extract.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Any
import math

import numpy as np
import cv2

from .landmark_spec import LandmarkSpec

HEAD_MODEL_POINTS = np.array([
    [0.0, 0.0, 0.0],          # Nose Tip (1) - Ref
    [0.0, -2.5, -1.5],        # Nose Bridge (6) - Stable (approx up/back from tip)
    [-2.25, 3.2, -1.35],      # Left Eye Outer (33)
    [2.25, 3.2, -1.35],       # Right Eye Outer (263)
    [-1.0, 3.2, -1.35],       # Left Eye Inner (133)
    [1.0, 3.2, -1.35],        # Right Eye Inner (362)
], dtype=np.float64)

# ... (rest of file) ...




def _dist2d(ax: float, ay: float, bx: float, by: float) -> float:
    dx = ax - bx
    dy = ay - by
    return math.sqrt(dx * dx + dy * dy)


def _mid2(a: Tuple[float, float], b: Tuple[float, float]) -> Tuple[float, float]:
    return ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)


def _avg_pts(pts: List[Tuple[float, float]]) -> Tuple[float, float]:
    if not pts:
        return (0.0, 0.0)
    sx = 0.0
    sy = 0.0
    for x, y in pts:
        sx += x
        sy += y
    n = float(len(pts))
    return (sx / n, sy / n)


@dataclass
class FeatureExtractor:
    """
    Converts FaceMesh landmarks into normalized features for ChannelComputer.

    Output keys (v1 minimum):
      - faceWidth
      - mouthGap_norm
      - mouthCenterX_norm
      - eyeGapL_norm, eyeGapR_norm
      - browGapL_norm, browGapR_norm
      - smileUpL_norm, smileUpR_norm
      - headYaw_norm, headPitch_norm, headRoll_norm
      (Optional later)
      - eyeLookLR_norm, eyeLookUD_norm  (if iris enabled)

    IMPORTANT:
    - Landmarks are normalized coordinates (x,y in 0..1).
    - We normalize by faceWidth = dist2D(LM33, LM263).
    """

    spec: LandmarkSpec = LandmarkSpec()
    enable_iris: bool = False  # only works if mediapipe FaceMesh refine_landmarks=True

    def extract(self, lm_xy: List[Tuple[float, float]]) -> Tuple[Dict[str, float], Dict[str, Any]]:
        """
        lm_xy: list of (x,y) normalized coords for all landmarks.
        Returns: (features, debug)
        """
        s = self.spec

        # --- FaceWidth (normalization scale) ---
        le = lm_xy[s.LEFT_EYE_OUTER]
        re = lm_xy[s.RIGHT_EYE_OUTER]
        face_w = _dist2d(le[0], le[1], re[0], re[1])
        # Safety against division by zero
        if face_w < 1e-6:
            face_w = 1e-6

        # --- Mouth gap (jaw open) ---
        up = lm_xy[s.UPPER_LIP_CENTER]
        lo = lm_xy[s.LOWER_LIP_CENTER]
        mouth_gap = _dist2d(up[0], up[1], lo[0], lo[1]) / face_w

        # --- Mouth center x relative to face center (jaw LR) ---
        ml = lm_xy[s.LEFT_MOUTH_CORNER]
        mr = lm_xy[s.RIGHT_MOUTH_CORNER]
        mouth_center = _mid2(ml, mr)
        face_center = _mid2(le, re)  # stable ref
        mouth_center_x = (mouth_center[0] - face_center[0]) / face_w  # signed

        # --- Eye gaps (blink) & Aspect Ratio (Robust) ---
        l_u = lm_xy[s.L_UPPER_LID]
        l_d = lm_xy[s.L_LOWER_LID]
        r_u = lm_xy[s.R_UPPER_LID]
        r_d = lm_xy[s.R_LOWER_LID]
        
        # Raw Gaps (norm by face width)
        eye_gap_l = _dist2d(l_u[0], l_u[1], l_d[0], l_d[1]) / face_w
        eye_gap_r = _dist2d(r_u[0], r_u[1], r_d[0], r_d[1]) / face_w
        
        # Aspect Ratio (Height / Width) - Better for Blink
        # Width of eye: 33->133 (Left), 362->263 (Right)
        lw_raw = _dist2d(lm_xy[s.LEFT_EYE_OUTER][0], lm_xy[s.LEFT_EYE_OUTER][1], 
                         lm_xy[s.LEFT_EYE_INNER][0], lm_xy[s.LEFT_EYE_INNER][1])
        rw_raw = _dist2d(lm_xy[s.RIGHT_EYE_OUTER][0], lm_xy[s.RIGHT_EYE_OUTER][1], 
                         lm_xy[s.RIGHT_EYE_INNER][0], lm_xy[s.RIGHT_EYE_INNER][1])
        
        eye_ratio_l = (_dist2d(l_u[0], l_u[1], l_d[0], l_d[1]) / max(1e-6, lw_raw))
        eye_ratio_r = (_dist2d(r_u[0], r_u[1], r_d[0], r_d[1]) / max(1e-6, rw_raw))

        # --- Brows (height relative to eye outer corners) ---
        # browGap = (eyeRef.y - browPoint.y) / faceWidth
        # If brow moves up, browPoint.y decreases -> browGap increases -> good.
        brow_l = lm_xy[s.LEFT_BROW_POINT]
        brow_r = lm_xy[s.RIGHT_BROW_POINT]
        brow_gap_l = (le[1] - brow_l[1]) / face_w
        brow_gap_r = (re[1] - brow_r[1]) / face_w

        # --- Smile Logic (Width + Lift) ---
        # 1. Width: (corner_R.x - corner_L.x) / face_w
        # This is rotation invariant for standard head poses.
        # When smiling, width increases.
        mw_raw = _dist2d(ml[0], ml[1], mr[0], mr[1])
        mouth_w = mw_raw / face_w

        # 2. Lift: (mouth_center.y - corner.y) / face_w
        # Positive when corners go up (corner y decreases).
        smile_up_l = (mouth_center[1] - ml[1]) / face_w
        smile_up_r = (mouth_center[1] - mr[1]) / face_w

        features: Dict[str, float] = {
            "faceWidth": float(face_w),
            "mouthGap_norm": float(mouth_gap),
            "mouthWidth_norm": float(mouth_w), # Added
            "mouthCenterX_norm": float(mouth_center_x),
            "eyeGapL_norm": float(eye_gap_l),
            "eyeGapR_norm": float(eye_gap_r),
            "eyeRatioL": float(eye_ratio_l), # Added
            "eyeRatioR": float(eye_ratio_r), # Added
            "chinYaw_norm": float((lm_xy[152][0] - face_center[0]) / face_w * 3.0), # Chin Yaw
            "browGapL_norm": float(brow_gap_l),
            "browGapR_norm": float(brow_gap_r),
            "smileUpL_norm": float(smile_up_l),
            "smileUpR_norm": float(smile_up_r),
        }

        # --- Head Pose (PnP) ---
        pose = self._solve_pose(lm_xy)
        if pose:
            features["headYaw_norm"] = float(pose[0])
            features["headPitch_norm"] = float(pose[1])
            features["headRoll_norm"] = float(pose[2])

        debug: Dict[str, Any] = {
            "face_center": face_center,
            "mouth_center": mouth_center,
        }

        # --- Optional iris gaze (later) ---
        if self.enable_iris:
            iris = s.iris_indices()
            # iris points exist only if refine_landmarks=True and indices present
            if len(lm_xy) > 476:
                l_iris = _avg_pts([lm_xy[i] for i in iris["left"]])
                r_iris = _avg_pts([lm_xy[i] for i in iris["right"]])

                # eye centers
                l_eye_center = _mid2(lm_xy[s.LEFT_EYE_OUTER], lm_xy[s.LEFT_EYE_INNER])
                r_eye_center = _mid2(lm_xy[s.RIGHT_EYE_OUTER], lm_xy[s.RIGHT_EYE_INNER])

                # normalize gaze by eye width (outer-inner distance)
                l_eye_w = _dist2d(lm_xy[s.LEFT_EYE_OUTER][0], lm_xy[s.LEFT_EYE_OUTER][1],
                                 lm_xy[s.LEFT_EYE_INNER][0], lm_xy[s.LEFT_EYE_INNER][1])
                r_eye_w = _dist2d(lm_xy[s.RIGHT_EYE_OUTER][0], lm_xy[s.RIGHT_EYE_OUTER][1],
                                 lm_xy[s.RIGHT_EYE_INNER][0], lm_xy[s.RIGHT_EYE_INNER][1])
                l_eye_w = max(l_eye_w, 1e-6)
                r_eye_w = max(r_eye_w, 1e-6)

                # gaze vec in normalized space
                l_gx = (l_iris[0] - l_eye_center[0]) / l_eye_w
                l_gy = (l_iris[1] - l_eye_center[1]) / l_eye_w
                r_gx = (r_iris[0] - r_eye_center[0]) / r_eye_w
                r_gy = (r_iris[1] - r_eye_center[1]) / r_eye_w

                # average both eyes, scale into roughly [-1..1]
                eye_lr = (l_gx + r_gx) * 0.5 * 6.0
                eye_ud = (l_gy + r_gy) * 0.5 * 6.0

                # Note: ChannelComputer clamps these later
                features["eyeLookLR_norm"] = float(eye_lr)
                features["eyeLookUD_norm"] = float(-eye_ud)  # invert so up is positive

                debug["l_iris"] = l_iris
                debug["r_iris"] = r_iris

        return features, debug

    def _solve_pose(self, lm_xy: List[Tuple[float, float]]) -> Optional[Tuple[float, float, float]]:
        """
        Geometric Head Pose Solver (Stable).
        Returns (yaw, pitch, roll) in normalized -1..1 range (approx +/- 50 deg).
        """
        s = self.spec
        
        # 1. Roll: Angle between eye outer corners
        le = lm_xy[s.LEFT_EYE_OUTER]
        re = lm_xy[s.RIGHT_EYE_OUTER]
        dx = re[0] - le[0]
        dy = re[1] - le[1]
        # angle in radians (y goes down)
        # if dy is positive (right is lower), head is tilted right (Clockwise) -> +Roll
        roll_rad = math.atan2(dy, dx)
        # Normalize: pi/4 (45 deg) is a lot. Let's say max roll is 45 deg.
        # factor = 1.0 / (pi/4) approx 1.27
        head_roll = roll_rad * 1.3
        
        # 2. Reference Center (midpoint of eyes)
        cx = (le[0] + re[0]) * 0.5
        cy = (le[1] + re[1]) * 0.5
        
        # 3. Nose Tip
        nose = lm_xy[s.NOSE_TIP]
        
        # 4. Face Width (approx scale)
        face_w = _dist2d(le[0], le[1], re[0], re[1])
        if face_w < 1e-6: face_w = 1e-6

        # 5. Yaw: Nose X offset from center
        # nose is usually slightly lower than eyes.
        # deviation x / width. 
        # range +/- 0.5 is huge. +/- 0.1 is common for 45 deg.
        # heuristic: yaw_norm = (nose.x - cx) / face_w * SENSITIVITY
        head_yaw = (nose[0] - cx) / face_w * 3.0
        
        # 6. Pitch: Nose Y offset from center
        # This is trickier because nose is NATURALLY below eyes.
        # We need a "neutral" offset.
        # Approx neutral nose y is cx.y + 0.2 * width
        neutral_y = cy + 0.25 * face_w
        head_pitch = (nose[1] - neutral_y) / face_w * 3.5
        
        # Clamp to -1..1
        def clamp(v): return max(-1.0, min(1.0, v))
        
        return (clamp(head_yaw), clamp(head_pitch), clamp(head_roll))
