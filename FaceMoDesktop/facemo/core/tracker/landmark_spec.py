# facemo/core/tracker/landmark_spec.py
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Dict


@dataclass(frozen=True)
class LandmarkSpec:
    """
    Central place for landmark indices used in v1.

    MediaPipe FaceMesh landmark indices (468 points, optional iris in refine mode).
    """

    # Face width normalization (outer eye corners)
    LEFT_EYE_OUTER: int = 33
    RIGHT_EYE_OUTER: int = 263

    # Eyes (blink gaps)
    L_UPPER_LID: int = 159
    L_LOWER_LID: int = 145
    R_UPPER_LID: int = 386
    R_LOWER_LID: int = 374

    # Eye corners (for eye center)
    LEFT_EYE_INNER: int = 133
    RIGHT_EYE_INNER: int = 362

    # Mouth
    UPPER_LIP_CENTER: int = 13
    LOWER_LIP_CENTER: int = 14
    LEFT_MOUTH_CORNER: int = 61
    RIGHT_MOUTH_CORNER: int = 291

    # Nose tip / face center helpers
    NOSE_TIP: int = 1

    # Brows (simple stable points)
    LEFT_BROW_POINT: int = 70
    RIGHT_BROW_POINT: int = 300

    def overlay_indices_v1(self) -> List[int]:
        """
        Subset of indices to draw as debug points (rich mask).
        """
        # Essential control points
        controls = [
            self.LEFT_EYE_OUTER, self.RIGHT_EYE_OUTER,
            self.LEFT_EYE_INNER, self.RIGHT_EYE_INNER,
            self.L_UPPER_LID, self.L_LOWER_LID,
            self.R_UPPER_LID, self.R_LOWER_LID,
            self.UPPER_LIP_CENTER, self.LOWER_LIP_CENTER,
            self.LEFT_MOUTH_CORNER, self.RIGHT_MOUTH_CORNER,
            self.LEFT_BROW_POINT, self.RIGHT_BROW_POINT,
            self.NOSE_TIP,
        ]
        
        # Additional visualization points (Contours)
        # Jawline (subset)
        jaw = [234, 93, 132, 58, 172, 136, 150, 149, 176, 148, 152, 377, 400, 378, 365, 397, 288, 361, 323, 454]
        # Lips Outer
        lips = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95, 78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]
        # Brows
        brows_l = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
        brows_r = [336, 296, 334, 293, 300, 276, 283, 282, 295, 285]
        # Nose bridge
        nose = [1, 2, 98, 327, 168, 6, 197, 195, 5]
        
        return list(set(controls + jaw + lips + brows_l + brows_r + nose))

    def iris_indices(self) -> Dict[str, List[int]]:
        """
        Iris ring indices appear when FaceMesh refine_landmarks=True.
        Left iris: 468-471
        Right iris: 473-476
        """
        return {
            "left": [468, 469, 470, 471],
            "right": [473, 474, 475, 476],
        }
