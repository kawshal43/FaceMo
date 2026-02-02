# facemo/ui/theme/palette.py
from dataclasses import dataclass

@dataclass(frozen=True)
class Palette:
    bg: str = "#F3F4F6"
    card: str = "#FFFFFF"
    text: str = "#111827"
    subtext: str = "#6B7280"
    border: str = "#E5E7EB"
    accent: str = "#2563EB"
    good: str = "#16A34A"
    bad: str = "#DC2626"
    warn: str = "#F59E0B"
