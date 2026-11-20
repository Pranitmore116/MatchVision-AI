"""
Computer Vision configuration and hardware detection.
"""
import os
from pathlib import Path
from typing import List, Dict, Tuple, Optional


class CVConfig:
    """Configuration parameters for the computer vision engine."""
    
    # Base directories
    CV_DIR: Path = Path(__file__).parent
    MODELS_DIR: Path = Path(__file__).parent.parent.parent / "models"
    
    # Model checkpoints
    # Default is yolov8n.pt (fast, lightweight, standard). Can be replaced with soccer-finetuned weights.
    DEFAULT_MODEL_NAME: str = "yolov8n.pt"
    DEFAULT_MODEL_PATH: Path = MODELS_DIR / DEFAULT_MODEL_NAME
    
    # Inference parameters
    DEFAULT_CONF_THRESHOLD: float = 0.40
    BALL_CONF_THRESHOLD: float = 0.20
    IOU_THRESHOLD: float = 0.45
    DEFAULT_IMG_SIZE: int = 640
    
    # Class mappings
    # Standard COCO classes: 0 = person, 32 = sports ball
    COCO_PERSON_CLASS_ID: int = 0
    COCO_BALL_CLASS_ID: int = 32
    
    # Semantic class names used in MatchVision AI
    CLASS_PLAYER: str = "player"
    CLASS_GOALKEEPER: str = "goalkeeper"
    CLASS_REFEREE: str = "referee"
    CLASS_BALL: str = "ball"
    
    # Visual Annotation Colors (BGR format for OpenCV)
    COLOR_TEAM_A: Tuple[int, int, int] = (235, 130, 50)       # Electric Blue (BGR)
    COLOR_TEAM_B: Tuple[int, int, int] = (60, 60, 230)        # Crimson Red (BGR)
    COLOR_BALL: Tuple[int, int, int] = (0, 235, 255)          # Bright Yellow (BGR)
    COLOR_REFEREE: Tuple[int, int, int] = (0, 215, 255)       # High-Visibility Yellow / Amber (BGR)
    COLOR_GOALKEEPER: Tuple[int, int, int] = (180, 50, 160)   # Distinct Purple (BGR)
    COLOR_UNCLASSIFIED: Tuple[int, int, int] = (150, 150, 150)# Slate Grey (BGR)
    
    # Tracking parameters (ByteTrack configuration)
    TRACK_BUFFER: int = 30         # Frames to keep lost tracks alive
    MATCH_THRESH: float = 0.70     # Second-stage association threshold
    MIN_BOX_AREA: float = 100.0    # Ignore noise bounding boxes
    
    # Team classification
    JERSEY_CROP_TOP_RATIO: float = 0.15      # Upper torso start
    JERSEY_CROP_BOTTOM_RATIO: float = 0.50   # Upper torso end
    JERSEY_CROP_WIDTH_RATIO: float = 0.70    # Center crop width ratio
    
    def __init__(self):
        self.MODELS_DIR.mkdir(parents=True, exist_ok=True)
        config_dir = self.MODELS_DIR / "ultralytics_config"
        config_dir.mkdir(parents=True, exist_ok=True)
        os.environ["YOLO_CONFIG_DIR"] = str(config_dir)
    
    @property
    def device(self) -> str:
        """
        Safely detect available inference device.
        Never claim GPU if PyTorch CUDA is not actually functional.
        """
        try:
            import torch
            if torch.cuda.is_available():
                return f"cuda:0"
        except Exception:
            pass
        return "cpu"
    
    @property
    def is_gpu_available(self) -> bool:
        """Check if GPU acceleration is operational."""
        return "cuda" in self.device
    
    def get_hardware_info(self) -> Dict[str, any]:
        """Return truthful hardware information for API status."""
        info = {
            "device": self.device,
            "gpu_available": self.is_gpu_available,
            "device_name": "CPU",
            "torch_version": "Not Installed",
            "cuda_version": None,
        }
        try:
            import torch
            info["torch_version"] = torch.__version__
            if torch.cuda.is_available():
                info["device_name"] = torch.cuda.get_device_name(0)
                info["cuda_version"] = torch.version.cuda
        except Exception:
            pass
        return info


cv_settings = CVConfig()
