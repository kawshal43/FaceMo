# facemo/core/channels/compute_channels.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Any, Tuple

from ..calibration.profile import CalibrationProfile


def clamp(x: float, lo: float, hi: float) -> float:
    if x < lo:
        return lo
    if x > hi:
        return hi
    return x


def clamp01(x: float) -> float:
    return clamp(x, 0.0, 1.0)


def clamp11(x: float) -> float:
    return clamp(x, -1.0, 1.0)


def safe_float(x: Any, default: float = 0.0) -> float:
    try:
        return float(x)
    except Exception:
        return default


def remap01(x: float, x0: float, x1: float) -> float:
    """
    Map x from [x0..x1] to [0..1] with clamp. Safe for swapped ranges.
    """
    a = safe_float(x0, 0.0)
    b = safe_float(x1, 1e-6)
    if abs(b - a) < 1e-9:
        return 0.0
    if b < a:
        a, b = b, a
    t = (x - a) / (b - a)
    return clamp01(t)


def get_neutral(profile: Optional[CalibrationProfile], key: str, fallback: float = 0.0) -> float:
    if profile is None:
        return fallback
    return safe_float(profile.features.neutral.get(key, fallback), fallback)


@dataclass
class ChannelComputer:
    """
    Convert normalized features -> channels.

    Expected input features (recommended keys):
      - faceWidth (optional)
      - mouthGap_norm
      - mouthCenterX_norm   (signed, relative to face center)
      - eyeGapL_norm, eyeGapR_norm
      - browGapL_norm, browGapR_norm
      - smileUpL_norm, smileUpR_norm   (corner lift)  OR compute proxy
      - headYaw_norm, headPitch_norm   (optional; if pose implemented)
      - eyeLookLR_norm, eyeLookUD_norm (optional; if iris implemented)

    All *_norm are already divided by FaceWidth (so stable across distance).
    """

    profile: Optional[CalibrationProfile] = None

    # defaults / fallbacks if no calibration
    # These values are reasonable starting points; calibration will improve.
    mouthGap_max_default: float = 0.35
    eyeGap_open_default: float = 0.09
    eyeGap_closed_default: float = 0.02
    mouthGap_max_default: float = 0.35
    eyeGap_open_default: float = 0.09
    eyeGap_closed_default: float = 0.02
    browGap_max_default: float = 0.01 # Extreme sensitivity (was 0.02)
    smileUp_max_default: float = 0.02 
    mouthWidth_max_increase: float = 0.02 # Extreme sensitivity (was 0.08)

    jawLR_deadzone: float = 0.05

    def compute(self, features: Dict[str, float]) -> Dict[str, float]:
        f = {k: safe_float(v, 0.0) for k, v in (features or {}).items()}

        # ----------- Head Pose (Primary) ----------
        # Geometric solver returns approx -1..1 range already.
        # Apple offsets from calibration (Neutral Pose).
        yaw0 = get_neutral(self.profile, "headYaw_norm", 0.0)
        pitch0 = get_neutral(self.profile, "headPitch_norm", 0.0)
        roll0 = get_neutral(self.profile, "headRoll_norm", 0.0)
        
        # ----------- Head Pose (Primary) ----------
        # DISABLED (User Request #2 - "Remove head rotating")
        headYaw = 0.0
        headPitch = 0.0
        headRoll = 0.0
        
        # ----------- Eye Gaze (Primary) ----------
        eyeLookLR = clamp11(f.get("eyeLookLR_norm", 0.0))
        eyeLookUD = clamp11(f.get("eyeLookUD_norm", 0.0))

        # ----------- Blink (Primary) - Aspect Ratio Based ----------
        # Robust against distance and face shape
        ratioL = f.get("eyeRatioL", 0.25)
        ratioR = f.get("eyeRatioR", 0.25)
        
        # Thresholds (Ratio)
        # Open ~0.25-0.30, Closed ~0.10-0.15
        ratioOpen = 0.28
        ratioClosed = 0.15 
        
        # We can also use neutral if available, but ratio is fairly universal
        # Let's simple remap: if ratio < 0.15 -> 1.0 blink
        
        blink_L = 1.0 - remap01(ratioL, ratioClosed, ratioOpen)
        blink_R = 1.0 - remap01(ratioR, ratioClosed, ratioOpen)
        
        blink_L = clamp01(blink_L)
        blink_R = clamp01(blink_R)

        # Gaze Clamping: If blinking, eyes often roll up/down or glitch.
        # Force gaze to neutral if eyes are mostly closed.
        if blink_L > 0.5 or blink_R > 0.5:
             eyeLookLR = 0.0
             eyeLookUD = 0.0

        # Derived lower lid follow
        lidLower_L = clamp01(blink_L * 0.35)
        lidLower_R = clamp01(blink_R * 0.35)

        # ----------- Jaw (Primary) ----------
        mouthGap = f.get("mouthGap_norm", 0.0)
        mouthGap0 = get_neutral(self.profile, "mouthGap_norm", 0.0)
        mouthGapMax = get_neutral(self.profile, "mouthGap_max_norm", self.mouthGap_max_default)
        
        if mouthGapMax <= mouthGap0:
            mouthGapMax = mouthGap0 + 1e-6

        jawOpen = remap01(mouthGap, mouthGap0, mouthGapMax)
        jawOpen = clamp01(jawOpen)

        # Jaw LR
        jawLR_raw = safe_float(f.get("mouthCenterX_norm", 0.0), 0.0)
        if abs(jawLR_raw) < self.jawLR_deadzone:
            jawLR = 0.0
        else:
            sign = 1.0 if jawLR_raw >= 0.0 else -1.0
            mag = (abs(jawLR_raw) - self.jawLR_deadzone) / max(1e-6, (1.0 - self.jawLR_deadzone))
            jawLR = sign * clamp01(mag)
        jawLR = clamp11(jawLR)

        # ----------- Brows (Primary) ----------
        browGapL = f.get("browGapL_norm", 0.0)
        browGapR = f.get("browGapR_norm", 0.0)
        brow0_L = get_neutral(self.profile, "browGapL_norm", 0.0)
        brow0_R = get_neutral(self.profile, "browGapR_norm", 0.0)
        browMax = get_neutral(self.profile, "browGap_max_norm", self.browGap_max_default)

        # Bidirectional Brows (Up/Down)
        # Up = Positive, Down = Negative
        # Use simple difference divided by max range
        rangeMax = self.browGap_max_default # detected range normalized
        
        browUp_L = clamp11((browGapL - brow0_L) / rangeMax)
        browUp_R = clamp11((browGapR - brow0_R) / rangeMax)

        # ----------- Smile (Secondary) ----------
        # ----------- Smile (Secondary) ----------
        # Improved: Mix of Lift (Corners Up) and Width (Mouth expanding)
        smileUpL = f.get("smileUpL_norm", 0.0)
        smileUpR = f.get("smileUpR_norm", 0.0)
        mouthW = f.get("mouthWidth_norm", 0.0)

        # Neutral baselines
        smileUp0_L = get_neutral(self.profile, "smileUpL_norm", 0.0)
        smileUp0_R = get_neutral(self.profile, "smileUpR_norm", 0.0)
        mouthW0 = get_neutral(self.profile, "mouthWidth_norm", 0.0)

        # Max ranges (how much change = 100% smile)
        smileMax = get_neutral(self.profile, "smileUp_max_norm", self.smileUp_max_default)
        widthMax = get_neutral(self.profile, "mouthWidth_max_increase", self.mouthWidth_max_increase)
        
        # 1. Lift Score
        s_lift_l = remap01(smileUpL, smileUp0_L, smileUp0_L + smileMax)
        s_lift_r = remap01(smileUpR, smileUp0_R, smileUp0_R + smileMax)
        
        # 2. Width Score (shared L/R)
        # Only count width increase
        s_width = 0.0
        if mouthW > mouthW0:
            s_width = remap01(mouthW, mouthW0, mouthW0 + widthMax)

        if mouthW > mouthW0:
            s_width = remap01(mouthW, mouthW0, mouthW0 + widthMax)

        # DISABLED Penalty: User reported smile not working. 
        # Better to have "always active" smile than suppressed one.
        # if jawOpen > 0.25:
        #    penalty = remap01(jawOpen, 0.25, 0.50)
        #    s_width *= (1.0 - penalty)

        # Combine: Max of either logic usually works best, OR weighted avg.
        # Width is very stable. Lift is classic. 
        # Let's take 'soft maximum': max(a, b) or (a+b)/2
        # Width is robust against head pitch.
        
        smile_L = clamp01(max(s_lift_l, s_width * 1.2)) # boost width influence
        smile_R = clamp01(max(s_lift_r, s_width * 1.2))

        # ----------- Lips / Chin (Secondary / Derived) ----------
        # "safe v1" logic from spec
        upperLipUp = clamp01(0.35 * ((smile_L + smile_R) * 0.5) + 0.15 * jawOpen)
        lowerLipDown = clamp01(jawOpen * 0.85)

        chin01 = clamp01(jawOpen * 0.55)
        chin02 = clamp01(jawOpen * 0.35)
        noseLift = clamp01(upperLipUp * 0.25)

        # Final channel dictionary
        channels: Dict[str, float] = {
            # Primary
            "headYaw": headYaw,
            "headPitch": headPitch,
            "headRoll": headRoll, # Added
            "eyeLookLR": eyeLookLR,
            "eyeLookUD": eyeLookUD,
            "blink_L": blink_L,
            "blink_R": blink_R,
            "jawOpen": jawOpen,
            "jawLR": jawLR,
            "browUp_L": browUp_L,
            "browUp_R": browUp_R,

            # Secondary / Derived
            "lidLower_L": lidLower_L,
            "lidLower_R": lidLower_R,
            "smile_L": smile_L,
            "smile_R": smile_R,
            "upperLipUp": upperLipUp,
            "lowerLipDown": lowerLipDown,
            "chin01": chin01,
            "chin02": chin02,
            "noseLift": noseLift,
        }
        return channels
