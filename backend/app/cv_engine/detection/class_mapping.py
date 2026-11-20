"""
Soccer class mappings for COCO and soccer-specific fine-tuned models.
"""
from typing import Dict, Optional, Tuple


class SoccerClassMapper:
    """
    Translates model-specific raw class indices into standardized MatchVision AI classes:
    - 'player'
    - 'goalkeeper'
    - 'referee'
    - 'ball'
    """

    # Standard COCO dataset classes (e.g. standard YOLOv8n / YOLOv8x)
    COCO_MAP: Dict[int, str] = {
        0: "player",       # COCO 'person' -> soccer player candidate
        32: "ball",        # COCO 'sports ball' -> football
    }

    # SoccerNet Tracking 4-class model standard
    SOCCERNET_MAP: Dict[int, str] = {
        0: "player",
        1: "goalkeeper",
        2: "referee",
        3: "ball",
        4: "unknown",
    }

    def __init__(self, model_type: str = "coco"):
        self.model_type = model_type.lower()
        if self.model_type in ("soccernet", "soccer"):
            self.mapping = self.SOCCERNET_MAP
        else:
            self.mapping = self.COCO_MAP

    def map_class(self, raw_class_id: int) -> Optional[str]:
        """
        Map a raw model class ID to a recognized soccer semantic class.
        Returns None if class should be filtered out (e.g. cars, benches).
        """
        return self.mapping.get(raw_class_id)

    def is_person_class(self, class_name: str) -> bool:
        """Check if class is a human participant on the pitch."""
        return class_name in ("player", "goalkeeper", "referee", "unknown")

    def is_ball_class(self, class_name: str) -> bool:
        """Check if class is a ball."""
        return class_name == "ball"
