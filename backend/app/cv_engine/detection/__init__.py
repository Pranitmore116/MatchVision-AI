"""CV Detection package."""
from .detector_interface import BaseDetector, Detection
from .class_mapping import SoccerClassMapper
from .detection_models import ModelRegistry
from .yolo_detector import YOLOSoccerDetector

__all__ = [
    "BaseDetector",
    "Detection",
    "SoccerClassMapper",
    "ModelRegistry",
    "YOLOSoccerDetector",
]
