# facemo/core/smoothing/ema.py
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Any


def clamp(x: float, lo: float, hi: float) -> float:
    if x < lo:
        return lo
    if x > hi:
        return hi
    return x


def safe_float(x: Any, default: float = 0.0) -> float:
    try:
        return float(x)
    except Exception:
        return default


@dataclass
class ExponentialSmoother:
    """
    Exponential Moving Average smoother per channel.

    alpha meaning:
      - alpha close to 1.0 => follows input more (less smoothing)
      - alpha close to 0.0 => smoother but more lag

    v1 recommended:
      - head pose: 0.75 - 0.90
      - blink:     0.60 - 0.75
      - mouth:     0.60 - 0.80
      - brows:     0.65 - 0.80

    This smoother supports per-channel overrides.
    """

    alpha: float = 0.65
    per_channel_alpha: Dict[str, float] = field(default_factory=dict)

    # internal state
    _state: Dict[str, float] = field(default_factory=dict, init=False)

    def set_alpha(self, alpha: float) -> None:
        self.alpha = clamp(safe_float(alpha, 0.65), 0.0, 1.0)

    def set_channel_alpha(self, key: str, alpha: float) -> None:
        self.per_channel_alpha[str(key)] = clamp(safe_float(alpha, self.alpha), 0.0, 1.0)

    def reset(self) -> None:
        self._state.clear()

    def apply(self, values: Dict[str, float]) -> Dict[str, float]:
        """
        Apply EMA smoothing and return a NEW dict.
        If a key is new, it initializes without lag (output = input on first frame).
        """
        if not values:
            return {}

        out: Dict[str, float] = {}
        for k, v in values.items():
            v = safe_float(v, 0.0)
            a = self.per_channel_alpha.get(k, self.alpha)
            a = clamp(safe_float(a, self.alpha), 0.0, 1.0)

            if k not in self._state:
                # first sample: no lag
                self._state[k] = v
                out[k] = v
                continue

            prev = self._state[k]
            # EMA: y = a*x + (1-a)*prev
            y = a * v + (1.0 - a) * prev
            self._state[k] = y
            out[k] = y

        # keep state keys if channels disappear? v1: keep state (less jitter when they return)
        return out
