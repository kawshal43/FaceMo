# facemo/core/channels/channel_set.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Literal


ChannelMode = Literal["unsigned", "signed"]


@dataclass(frozen=True)
class ChannelDef:
    """
    Defines a channel:
    - key: unique name used in packets and Blender mapping
    - mode: "unsigned" => [0..1], "signed" => [-1..1]
    - description: optional doc string
    """
    key: str
    mode: ChannelMode = "unsigned"
    description: str = ""


class ChannelSet:
    """
    Canonical channel definitions and ordering.
    """

    def __init__(self, defs: List[ChannelDef]):
        self.defs = list(defs)
        self._by_key: Dict[str, ChannelDef] = {d.key: d for d in self.defs}

    def keys(self) -> List[str]:
        return [d.key for d in self.defs]

    def get(self, key: str) -> Optional[ChannelDef]:
        return self._by_key.get(key)

    def modes(self) -> Dict[str, ChannelMode]:
        return {d.key: d.mode for d in self.defs}

    @staticmethod
    def default_v1() -> "ChannelSet":
        """
        Final list to stream (matches your spec).
        v1: headYaw/headPitch and eyeLookLR/UD are included, but you can keep them 0
        until you implement pose/iris later.
        """
        defs = [
            # Primary
            ChannelDef("headYaw", "signed", "Head yaw normalized (-1..+1)"),
            ChannelDef("headPitch", "signed", "Head pitch normalized (-1..+1)"),

            ChannelDef("eyeLookLR", "signed", "Eye look left/right normalized (-1..+1)"),
            ChannelDef("eyeLookUD", "signed", "Eye look up/down normalized (-1..+1)"),

            ChannelDef("blink_L", "unsigned", "Left blink 0..1"),
            ChannelDef("blink_R", "unsigned", "Right blink 0..1"),

            ChannelDef("jawOpen", "unsigned", "Jaw open 0..1"),
            ChannelDef("jawLR", "signed", "Jaw left/right -1..+1"),

            ChannelDef("browUp_L", "unsigned", "Left brow up 0..1"),
            ChannelDef("browUp_R", "unsigned", "Right brow up 0..1"),

            # Secondary + Derived
            ChannelDef("lidLower_L", "unsigned", "Lower lid follow 0..1"),
            ChannelDef("lidLower_R", "unsigned", "Lower lid follow 0..1"),

            ChannelDef("smile_L", "unsigned", "Left smile 0..1"),
            ChannelDef("smile_R", "unsigned", "Right smile 0..1"),

            ChannelDef("upperLipUp", "unsigned", "Upper lip up 0..1 (optional)"),
            ChannelDef("lowerLipDown", "unsigned", "Lower lip down 0..1"),

            ChannelDef("chin01", "unsigned", "Chin support 0..1"),
            ChannelDef("chin02", "unsigned", "Chin support 0..1"),

            ChannelDef("noseLift", "unsigned", "Nose lift 0..1 (optional)"),
        ]
        return ChannelSet(defs)
