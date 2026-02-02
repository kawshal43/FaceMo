# facemo/core/__init__.py

# Camera
from .camera import (
    CameraManager,
    CameraInfo,
    FrameSource,
    FramePacket,
)

# Tracker
from .tracker import (
    LandmarkSpec,
    FeatureExtractor,
    MediaPipeFaceMeshProcessor,
)

# Channels
from .channels import (
    ChannelDef,
    ChannelSet,
    ChannelComputer,
)

# Calibration
from .calibration import (
    CalibrationProfile,
    ChannelCalib,
    FeatureCalib,
    Calibrator,
    CalibStage,
)

# Smoothing
from .smoothing import (
    ExponentialSmoother,
)

# Networking
from .net import (
    ProtocolSpec,
    FrameCodec,
    PacketFramer,
    TcpClient,
    TcpClientState,
    TcpClientStats,
    build_frame_packet,
)

# Runtime
from .runtime import (
    Engine,
    EngineConfig,
    FrameProcessor,
    HealthSnapshot,
    EngineState,
)

__all__ = [
    # Camera
    "CameraManager",
    "CameraInfo",
    "FrameSource",
    "FramePacket",

    # Tracker
    "LandmarkSpec",
    "FeatureExtractor",
    "MediaPipeFaceMeshProcessor",

    # Channels
    "ChannelDef",
    "ChannelSet",
    "ChannelComputer",

    # Calibration
    "CalibrationProfile",
    "ChannelCalib",
    "FeatureCalib",
    "Calibrator",
    "CalibStage",

    # Smoothing
    "ExponentialSmoother",

    # Networking
    "ProtocolSpec",
    "FrameCodec",
    "PacketFramer",
    "TcpClient",
    "TcpClientState",
    "TcpClientStats",
    "build_frame_packet",

    # Runtime
    "Engine",
    "EngineConfig",
    "FrameProcessor",
    "HealthSnapshot",
    "EngineState",
]
