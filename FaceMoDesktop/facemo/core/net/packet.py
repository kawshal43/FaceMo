# facemo/core/net/packet.py
from __future__ import annotations

from typing import Any, Dict, Optional
import time


def _now_ms() -> int:
    return int(time.time() * 1000)


def build_frame_packet(
    *,
    spec_name: str,
    spec_version: int,
    ts_ms: Optional[int],
    frame_index: int,
    fps: float,
    channels: Dict[str, float],
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Build the stable packet schema sent to Blender.

    IMPORTANT: Keep this schema stable. Blender addon will rely on it.

    Packet schema v1:
    {
      "type": "frame",
      "proto": {"name": "facemo", "version": 1},
      "ts_ms": 123456789,
      "frame_index": 42,
      "fps": 29.97,
      "channels": {"jawOpen":0.52, "blink_L":0.1, ...},
      "meta": {...optional...}
    }
    """
    return {
        "type": "frame",
        "proto": {"name": spec_name, "version": int(spec_version)},
        "ts_ms": int(ts_ms if ts_ms is not None else _now_ms()),
        "frame_index": int(frame_index),
        "fps": float(fps),
        "channels": {k: float(v) for k, v in (channels or {}).items()},
        "meta": dict(meta or {}),
    }
