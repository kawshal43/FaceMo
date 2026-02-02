# facemo/core/calibration/calibrator.py
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional, Tuple, Any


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
    """Map x from [x0..x1] to [0..1] with clamp. Handles swapped ranges safely."""
    a = safe_float(x0, 0.0)
    b = safe_float(x1, 1e-6)
    if abs(b - a) < 1e-9:
        return 0.0
    if b < a:
        a, b = b, a
    t = (x - a) / (b - a)
    return clamp01(t)


class CalibStage(str, Enum):
    IDLE = "idle"
    CAPTURE_NEUTRAL = "capture_neutral"
    CAPTURE_EXTREMES = "capture_extremes"
    DONE = "done"


@dataclass
class CalibHints:
    """
    Optional hints that guide the calibrator how to interpret channels.
    - unsigned: [0..1], we track max (and can track min if needed)
    - signed:   [-1..1], we track min and max
    """
    mode: str  # "unsigned" | "signed"
    # For unsigned channels, sometimes you want a minimum too (rare). Default False.
    track_min_for_unsigned: bool = False


class Calibrator:
    """
    The Calibrator updates a CalibrationProfile using incoming:
      - features: Dict[str, float]  (raw normalized measures)
      - channels: Dict[str, float]  (computed channel values)

    It supports a simple workflow:
      1) begin_neutral() and feed frames for ~1-2 seconds
      2) end_neutral()
      3) begin_extremes() and feed frames while user performs expressions
      4) end_extremes()

    IMPORTANT:
    - This calibrator does NOT compute channels. Your tracker/channels system does that.
    - This calibrator only records neutral baselines and min/max observed.
    """

    def __init__(self, profile):
        # Lazy import to avoid circular imports in some setups
        from .profile import CalibrationProfile

        if not isinstance(profile, CalibrationProfile):
            raise TypeError("Calibrator expects a CalibrationProfile")
        self.profile = profile

        self.stage: CalibStage = CalibStage.IDLE
        self._neutral_accum: Dict[str, Tuple[float, int]] = {}  # key -> (sum, count)
        self._neutral_channel_accum: Dict[str, Tuple[float, int]] = {}
        self._hints: Dict[str, CalibHints] = {}

    # --------- Configuration / hints ----------
    def set_channel_hints(self, hints: Dict[str, CalibHints]) -> None:
        """
        Example:
          calibrator.set_channel_hints({
            "jawOpen": CalibHints("unsigned"),
            "blink_L": CalibHints("unsigned"),
            "jawLR":   CalibHints("signed"),
          })
        """
        self._hints = dict(hints)

    def _mode_for_channel(self, key: str) -> str:
        h = self._hints.get(key)
        if h and h.mode in ("unsigned", "signed"):
            return h.mode
        # Default: unsigned (0..1)
        return "unsigned"

    def _track_min_for_unsigned(self, key: str) -> bool:
        h = self._hints.get(key)
        return bool(h.track_min_for_unsigned) if h else False

    # --------- Workflow ----------
    def begin_neutral(self) -> None:
        self.stage = CalibStage.CAPTURE_NEUTRAL
        self._neutral_accum.clear()
        self._neutral_channel_accum.clear()

    def end_neutral(self) -> None:
        # finalize neutral feature baselines
        for k, (s, n) in self._neutral_accum.items():
            if n > 0:
                self.profile.features.neutral[k] = s / n

        # finalize neutral channel baselines (optional; usually 0 but can help)
        for k, (s, n) in self._neutral_channel_accum.items():
            if n > 0:
                mode = self._mode_for_channel(k)
                ch = self.profile.ensure_channel(k, mode=mode)
                ch.neutral = s / n

        self.profile.touch()
        self.stage = CalibStage.IDLE

    def begin_extremes(self) -> None:
        self.stage = CalibStage.CAPTURE_EXTREMES
        # Do NOT clear existing channel min/max; we may refine them
        # If you want "fresh extremes", call reset_extremes() first.

    def reset_extremes(self) -> None:
        for k in list(self.profile.channels.keys()):
            self.profile.channels[k].min_val = None
            self.profile.channels[k].max_val = None
        self.profile.touch()

    def end_extremes(self) -> None:
        self.profile.touch()
        self.stage = CalibStage.DONE

    # --------- Feeding frames ----------
    def feed(self, features: Optional[Dict[str, float]] = None, channels: Optional[Dict[str, float]] = None) -> None:
        """
        Call per frame.
        - features: raw normalized features (recommended)
        - channels: channel values from compute_channels.py (recommended)
        """
        features = features or {}
        channels = channels or {}

        if self.stage == CalibStage.CAPTURE_NEUTRAL:
            self._accum_neutral_features(features)
            self._accum_neutral_channels(channels)
            return

        if self.stage == CalibStage.CAPTURE_EXTREMES:
            self._update_extremes(channels)
            return

        # IDLE/DONE: ignore feeds

    def _accum_neutral_features(self, features: Dict[str, float]) -> None:
        for k, v in features.items():
            v = safe_float(v, 0.0)
            s, n = self._neutral_accum.get(k, (0.0, 0))
            self._neutral_accum[k] = (s + v, n + 1)

    def _accum_neutral_channels(self, channels: Dict[str, float]) -> None:
        for k, v in channels.items():
            v = safe_float(v, 0.0)
            s, n = self._neutral_channel_accum.get(k, (0.0, 0))
            self._neutral_channel_accum[k] = (s + v, n + 1)

    def _update_extremes(self, channels: Dict[str, float]) -> None:
        for k, v in channels.items():
            v = safe_float(v, 0.0)
            mode = self._mode_for_channel(k)
            ch = self.profile.ensure_channel(k, mode=mode)

            if mode == "unsigned":
                # track max by default
                if ch.max_val is None or v > ch.max_val:
                    ch.max_val = v
                # optionally track min for unsigned
                if self._track_min_for_unsigned(k):
                    if ch.min_val is None or v < ch.min_val:
                        ch.min_val = v

            else:  # signed
                if ch.min_val is None or v < ch.min_val:
                    ch.min_val = v
                if ch.max_val is None or v > ch.max_val:
                    ch.max_val = v

        self.profile.touch()

    # --------- Helpers to compute remap parameters ----------
    def get_unsigned_range(self, key: str, fallback_max: float = 1.0) -> Tuple[float, float]:
        """
        Returns (neutral, max) for unsigned channel remapping.
        """
        ch = self.profile.channels.get(key)
        neutral = 0.0
        maxv = fallback_max
        if ch:
            neutral = safe_float(ch.neutral, 0.0)
            if ch.max_val is not None:
                maxv = safe_float(ch.max_val, fallback_max)
        # Ensure max > neutral
        if maxv <= neutral:
            maxv = neutral + 1e-6
        return neutral, maxv

    def get_signed_range(self, key: str, fallback: float = 1.0) -> Tuple[float, float, float]:
        """
        Returns (min, neutral, max) for signed channel remapping.
        """
        ch = self.profile.channels.get(key)
        minv, neutral, maxv = -fallback, 0.0, fallback
        if ch:
            neutral = safe_float(ch.neutral, 0.0)
            if ch.min_val is not None:
                minv = safe_float(ch.min_val, minv)
            if ch.max_val is not None:
                maxv = safe_float(ch.max_val, maxv)

        # Ensure correct order
        if minv >= neutral:
            minv = neutral - 1e-6
        if maxv <= neutral:
            maxv = neutral + 1e-6
        return minv, neutral, maxv

    # --------- Normalize channels using calibration ----------
    def normalize_channel(self, key: str, value: float) -> float:
        """
        Convert a raw channel value into a normalized channel output:
          unsigned => [0..1]
          signed   => [-1..1]
        using stored calibration ranges.

        This function is optional, but very useful.
        """
        value = safe_float(value, 0.0)
        mode = self._mode_for_channel(key)
        ch = self.profile.channels.get(key)

        if mode == "unsigned":
            n0, n1 = self.get_unsigned_range(key, fallback_max=1.0)
            return remap01(value, n0, n1)

        # signed
        if ch is None:
            return clamp11(value)  # best effort
        minv, neutral, maxv = self.get_signed_range(key, fallback=1.0)
        if value >= neutral:
            # map [neutral..max] => [0..1]
            t = remap01(value, neutral, maxv)
            return clamp11(t)
        else:
            # map [neutral..min] => [0..-1]
            t = remap01(value, neutral, minv)  # note: swapped internally
            return clamp11(-t)

    def normalize_all(self, channels: Dict[str, float]) -> Dict[str, float]:
        """
        Returns a normalized copy based on calibration:
          unsigned => 0..1
          signed   => -1..1
        """
        out: Dict[str, float] = {}
        for k, v in channels.items():
            out[k] = self.normalize_channel(k, v)
        return out
