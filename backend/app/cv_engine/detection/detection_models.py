"""
Manifest and metadata registry for supported detection models.
"""
from typing import Dict, Any, List
from pathlib import Path
from ..config import cv_settings


class ModelRegistry:
    """Registry documenting supported deep learning models and their sources."""

    MODELS: Dict[str, Dict[str, Any]] = {
        "yolov8n.pt": {
            "name": "YOLOv8 Nano (COCO Pretrained)",
            "classes": ["player", "ball"],
            "parameters": "3.2M",
            "size_mb": 6.2,
            "speed": "Ultra Fast (~80-120 FPS on GPU, ~20-35 FPS on CPU)",
            "purpose": "Real-time soccer player candidate and sports ball detection",
            "source": "https://github.com/ultralytics/assets/releases/download/v0.0.0/yolov8n.pt",
            "official_license": "AGPL-3.0",
        },
        "yolov8s.pt": {
            "name": "YOLOv8 Small (COCO Pretrained)",
            "classes": ["player", "ball"],
            "parameters": "11.2M",
            "size_mb": 22.5,
            "speed": "Balanced (~60-90 FPS on GPU, ~12-20 FPS on CPU)",
            "purpose": "Higher accuracy player and ball localization",
            "source": "https://github.com/ultralytics/assets/releases/download/v0.0.0/yolov8s.pt",
            "official_license": "AGPL-3.0",
        },
        "soccernet_tracking_yolov8.pt": {
            "name": "SoccerNet Tracking Fine-Tuned YOLOv8",
            "classes": ["player", "goalkeeper", "referee", "ball"],
            "parameters": "25.9M",
            "size_mb": 52.0,
            "speed": "Specialized Soccer Detection",
            "purpose": "Distinguishes goalkeepers, referees, and players directly via weights",
            "source": "https://huggingface.co/SoccerNet",
            "official_license": "SoccerNet Research License",
        },
        "ball_detector_yolov8.pt": {
            "name": "InFactory Soccer Ball Tracking Model",
            "classes": ["ball"],
            "parameters": "3.2M",
            "size_mb": 6.5,
            "speed": "High Frame Rate Ball Specialist",
            "purpose": "High-sensitivity small-ball detection in motion blur",
            "source": "https://huggingface.co/datasets/infactory-ai/ball-tracking",
            "official_license": "CC-BY-4.0",
        },
    }

    @classmethod
    def list_models(cls) -> List[Dict[str, Any]]:
        """List all registered models with local availability status."""
        items = []
        for filename, info in cls.MODELS.items():
            local_path = cv_settings.MODELS_DIR / filename
            is_present = local_path.exists()
            items.append({
                "model_id": filename,
                "name": info["name"],
                "classes": info["classes"],
                "size_mb": info["size_mb"],
                "speed": info["speed"],
                "purpose": info["purpose"],
                "is_downloaded": is_present,
                "local_path": str(local_path) if is_present else None,
                "source_url": info["source"],
                "license": info["official_license"],
            })
        return items

    @classmethod
    def get_model_path(cls, model_name: str) -> Path:
        """Resolve model path inside models directory."""
        return cv_settings.MODELS_DIR / model_name
