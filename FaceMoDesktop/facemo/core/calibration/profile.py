# facemo/core/calibration/profile.py
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Dict, Any, Optional
import json
import time
import os


def _now_ms() -> int:
    return int(time.time() * 1000)


@dataclass
class FeatureCalib:
    """
    Stores neutral baselines for raw features (optional but useful).
    Example features you might store:
      - faceWidth
      - mouthGap_norm
      - eyeGapL_norm, eyeGapR_norm
      - browHL_norm, browHR_norm
    """
    neutral: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"neutral": dict(self.neutral)}

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "FeatureCalib":
        fc = FeatureCalib()
        fc.neutral = dict(d.get("neutral", {}))
        return fc


@dataclass
class ChannelCalib:
    """
    Stores calibration for channels.
    For each channel, we store:
      - neutral (usually 0)
      - min_val (for -1..1 channels or for closed values)
      - max_val (for 0..1 channels, max observed)
      - mode: "signed" or "unsigned"
         signed   => output range [-1..+1] (e.g. jawLR, headYaw normalized)
         unsigned => output range [0..1]   (e.g. jawOpen, blink)
    """
    mode: str = "unsigned"  # "unsigned" or "signed"
    neutral: float = 0.0
    min_val: Optional[float] = None
    max_val: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "neutral": float(self.neutral),
            "min_val": None if self.min_val is None else float(self.min_val),
            "max_val": None if self.max_val is None else float(self.max_val),
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "ChannelCalib":
        return ChannelCalib(
            mode=str(d.get("mode", "unsigned")),
            neutral=float(d.get("neutral", 0.0)),
            min_val=d.get("min_val", None),
            max_val=d.get("max_val", None),
        )


@dataclass
class CalibrationProfile:
    """
    Single calibration profile for the user/session.
    This profile is what you save/load from facemo/data/calibration/*.json
    """
    version: str = "1.0"
    name: str = "default"
    created_ms: int = field(default_factory=_now_ms)
    updated_ms: int = field(default_factory=_now_ms)

    # Baseline raw features (optional but recommended)
    features: FeatureCalib = field(default_factory=FeatureCalib)

    # Per-channel calibration
    channels: Dict[str, ChannelCalib] = field(default_factory=dict)

    # Metadata (camera name, model, user notes)
    meta: Dict[str, Any] = field(default_factory=dict)

    def touch(self) -> None:
        self.updated_ms = _now_ms()

    def ensure_channel(self, key: str, mode: str = "unsigned") -> ChannelCalib:
        if key not in self.channels:
            self.channels[key] = ChannelCalib(mode=mode)
            self.touch()
        # If mode differs, do not force overwrite automatically (avoid surprise)
        return self.channels[key]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "name": self.name,
            "created_ms": self.created_ms,
            "updated_ms": self.updated_ms,
            "features": self.features.to_dict(),
            "channels": {k: v.to_dict() for k, v in self.channels.items()},
            "meta": dict(self.meta),
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "CalibrationProfile":
        prof = CalibrationProfile(
            version=str(d.get("version", "1.0")),
            name=str(d.get("name", "default")),
            created_ms=int(d.get("created_ms", _now_ms())),
            updated_ms=int(d.get("updated_ms", _now_ms())),
        )
        prof.features = FeatureCalib.from_dict(d.get("features", {}))
        prof.channels = {k: ChannelCalib.from_dict(v) for k, v in dict(d.get("channels", {})).items()}
        prof.meta = dict(d.get("meta", {}))
        return prof

    # ---------- Persistence ----------
    def save_json(self, filepath: str) -> None:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        self.touch()
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    @staticmethod
    def load_json(filepath: str) -> "CalibrationProfile":
        with open(filepath, "r", encoding="utf-8") as f:
            d = json.load(f)
        return CalibrationProfile.from_dict(d)
