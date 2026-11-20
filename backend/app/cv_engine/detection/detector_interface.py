"""
Detector interface and Detection data structure.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
import numpy as np


@dataclass
class Detection:
    """Individual object detection item."""
    frame_idx: int
    timestamp: float
    bbox: List[float]  # [x1, y1, x2, y2] in pixels
    confidence: float
    class_id: int
    class_name: str     # 'player', 'goalkeeper', 'referee', 'ball'
    model_id: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert detection to JSON-serializable dictionary."""
        return {
            "frame_idx": self.frame_idx,
            "timestamp": round(self.timestamp, 3) if self.timestamp is not None else 0.0,
            "bbox": [round(c, 2) if c is not None else 0.0 for c in self.bbox],
            "confidence": round(self.confidence, 4) if self.confidence is not None else 0.0,
            "class_id": self.class_id,
            "class_name": self.class_name,
            "model_id": self.model_id,
        }

    @property
    def center(self) -> List[float]:
        """Calculate bounding box center (cx, cy)."""
        return [(self.bbox[0] + self.bbox[2]) / 2.0, (self.bbox[1] + self.bbox[3]) / 2.0]

    @property
    def bottom_center(self) -> List[float]:
        """Calculate pitch contact point (cx, y2)."""
        return [(self.bbox[0] + self.bbox[2]) / 2.0, self.bbox[3]]


class BaseDetector(ABC):
    """Abstract interface for soccer object detectors."""

    @abstractmethod
    def load_model(self) -> bool:
        """Load weights into memory on the appropriate device."""
        pass

    @abstractmethod
    def detect(
        self,
        frame: np.ndarray,
        frame_idx: int = 0,
        timestamp: float = 0.0,
        conf_threshold: Optional[float] = None
    ) -> List[Detection]:
        """
        Run inference on a single BGR frame.
        
        Returns:
            List of Detection objects.
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if model checkpoint exists and can be loaded."""
        pass

    @abstractmethod
    def get_info(self) -> Dict[str, Any]:
        """Return model metadata and class mapping info."""
        pass
