# facemo/ui/theme/style.py
from __future__ import annotations
from pathlib import Path

def load_stylesheet() -> str:
    qss_path = Path(__file__).with_name("style.qss")
    try:
        return qss_path.read_text(encoding="utf-8")
    except Exception:
        return ""
