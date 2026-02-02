# facemo/core/net/protocol.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional
import json
import struct


@dataclass(frozen=True)
class ProtocolSpec:
    """
    Protocol versioning and constants.
    """
    name: str = "facemo"
    version: int = 1  # bump when packet schema changes

    # framing
    # 4-byte big-endian unsigned length prefix
    max_frame_bytes: int = 2 * 1024 * 1024  # 2 MB safety cap


class FrameCodec:
    """
    JSON codec. Keep it simple and stable.
    """
    @staticmethod
    def encode(obj: Dict[str, Any]) -> bytes:
        # compact JSON to reduce bandwidth
        s = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
        return s.encode("utf-8")

    @staticmethod
    def decode(data: bytes) -> Dict[str, Any]:
        return json.loads(data.decode("utf-8"))


class PacketFramer:
    """
    Length-prefixed framing:
      [u32_be_length][payload_bytes]
    Prevents partial reads and JSON cut-off issues.
    """
    LEN_STRUCT = struct.Struct(">I")  # 4 bytes big-endian

    def __init__(self, spec: Optional[ProtocolSpec] = None):
        self.spec = spec or ProtocolSpec()

    def pack(self, payload: bytes) -> bytes:
        n = len(payload)
        if n <= 0:
            raise ValueError("Cannot pack empty payload")
        if n > self.spec.max_frame_bytes:
            raise ValueError(f"Payload too large: {n} bytes (max {self.spec.max_frame_bytes})")
        return self.LEN_STRUCT.pack(n) + payload

    def unpack_from_buffer(self, buf: bytearray) -> Optional[bytes]:
        """
        Attempt to extract one full payload from buffer.
        Returns payload bytes if available, else None.
        Removes consumed bytes from buffer.
        """
        if len(buf) < self.LEN_STRUCT.size:
            return None
        (n,) = self.LEN_STRUCT.unpack(buf[: self.LEN_STRUCT.size])
        if n <= 0 or n > self.spec.max_frame_bytes:
            # framing corrupted
            raise ValueError(f"Invalid frame size: {n}")
        total = self.LEN_STRUCT.size + n
        if len(buf) < total:
            return None
        payload = bytes(buf[self.LEN_STRUCT.size : total])
        del buf[:total]
        return payload
