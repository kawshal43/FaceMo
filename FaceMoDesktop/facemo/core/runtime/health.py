# facemo/core/runtime/health.py
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Dict, Any
import time


class EngineState(str, Enum):
    IDLE = "idle"
    STARTING = "starting"
    LIVE = "live"
    STOPPING = "stopping"
    ERROR = "error"


def _now_ms() -> int:
    return int(time.time() * 1000)


@dataclass
class HealthSnapshot:
    """
    A lightweight diagnostic snapshot for UI panels.
    """
    state: EngineState = EngineState.IDLE
    last_error: str = ""

    # timing
    started_ms: int = 0
    last_frame_ms: int = 0
    last_send_ms: int = 0

    # fps
    fps: float = 0.0

    # counters
    frames_processed: int = 0
    frames_sent: int = 0
    frames_dropped: int = 0

    # network
    connected: bool = False
    host: str = ""
    port: int = 0

    # camera
    camera_index: int = 0
    camera_w: int = 0
    camera_h: int = 0

    # extra debug
    extra: Dict[str, Any] = field(default_factory=dict)

    def mark_error(self, msg: str) -> None:
        self.state = EngineState.ERROR
        self.last_error = msg
        self.extra["error_ms"] = _now_ms()
