# facemo/core/net/tcp_client.py
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Dict, Any
import socket
import time

from .protocol import ProtocolSpec, PacketFramer, FrameCodec
from .packet import build_frame_packet


class TcpClientState(str, Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"


@dataclass
class TcpClientStats:
    state: TcpClientState = TcpClientState.DISCONNECTED
    last_error: str = ""
    connected_since_ms: int = 0
    last_send_ms: int = 0
    sent_frames: int = 0
    dropped_frames: int = 0


class TcpClient:
    """
    Desktop -> Blender TCP client.
    - connect() on Start
    - send_frame() each frame
    - disconnect() on Stop

    Uses length-prefixed JSON frames.
    """

    def __init__(
        self,
        host: str,
        port: int,
        *,
        spec: Optional[ProtocolSpec] = None,
        connect_timeout_sec: float = 2.0,
        send_timeout_sec: float = 0.25,
        nagle_off: bool = True,
    ):
        self.host = str(host)
        self.port = int(port)

        self.spec = spec or ProtocolSpec()
        self.framer = PacketFramer(self.spec)
        self.codec = FrameCodec()

        self.connect_timeout_sec = float(connect_timeout_sec)
        self.send_timeout_sec = float(send_timeout_sec)
        self.nagle_off = bool(nagle_off)

        self._sock: Optional[socket.socket] = None
        self.stats = TcpClientStats()

    # ---------- Helpers ----------
    @staticmethod
    def _now_ms() -> int:
        return int(time.time() * 1000)

    def is_connected(self) -> bool:
        return self._sock is not None and self.stats.state == TcpClientState.CONNECTED

    # ---------- Lifecycle ----------
    def connect(self) -> bool:
        """
        Try to connect once. Do NOT loop forever here.
        Engine decides if/when to retry.
        """
        self.disconnect()
        self.stats = TcpClientStats(state=TcpClientState.CONNECTING)

        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(self.connect_timeout_sec)

            if self.nagle_off:
                try:
                    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                except Exception:
                    pass

            s.connect((self.host, self.port))

            # After connect, set send timeout (non-blocking-ish behavior)
            s.settimeout(self.send_timeout_sec)

            self._sock = s
            self.stats.state = TcpClientState.CONNECTED
            self.stats.connected_since_ms = self._now_ms()
            self.stats.last_error = ""
            print(f"[FaceMo Client] Connected to {self.host}:{self.port}")
            return True

        except Exception as e:
            self._sock = None
            self.stats.state = TcpClientState.ERROR
            self.stats.last_error = str(e)
            print(f"[FaceMo Client] Connect failed: {e}")
            return False

    def disconnect(self) -> None:
        s = self._sock
        self._sock = None
        if s is not None:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            try:
                s.close()
            except Exception:
                pass
        self.stats.state = TcpClientState.DISCONNECTED

    # ---------- Send ----------
    def send_frame(
        self,
        *,
        frame_index: int,
        fps: float,
        channels: Dict[str, float],
        ts_ms: Optional[int] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Returns True if frame was sent successfully, else False.
        """
        if not self.is_connected():
            self.stats.dropped_frames += 1
            return False

        pkt = build_frame_packet(
            spec_name=self.spec.name,
            spec_version=self.spec.version,
            ts_ms=ts_ms,
            frame_index=frame_index,
            fps=fps,
            channels=channels,
            meta=meta,
        )

        payload = self.codec.encode(pkt)
        framed = self.framer.pack(payload)

        try:
            # sendall ensures the entire framed packet is delivered
            self._sock.sendall(framed)
            self.stats.sent_frames += 1
            self.stats.last_send_ms = self._now_ms()
            return True

        except Exception as e:
            # Connection likely broke
            self.stats.last_error = str(e)
            self.stats.state = TcpClientState.ERROR
            self.stats.dropped_frames += 1
            print(f"[FaceMo Client] Send error: {e}")
            self.disconnect()
            return False

    # ---------- Convenience: reconnect policy ----------
    def reconnect_if_needed(self, min_interval_sec: float = 0.75) -> bool:
        """
        Simple, safe reconnect helper. Call from engine when in LIVE state.
        It won't spam connect attempts.
        """
        if self.is_connected():
            return True

        now = time.time()
        # store last attempt time in a private attribute
        last = getattr(self, "_last_reconnect_attempt", 0.0)
        if (now - last) < float(min_interval_sec):
            return False

        setattr(self, "_last_reconnect_attempt", now)
        return self.connect()
