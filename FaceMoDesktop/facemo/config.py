# facemo/config.py
from dataclasses import dataclass

@dataclass
class AppConfig:
    default_host: str = "127.0.0.1"
    default_port: int = 9000
    default_camera_index: int = 0
    ui_fps: int = 30
