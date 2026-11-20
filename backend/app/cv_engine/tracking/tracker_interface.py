"""
Tracking interfaces and TrackedObject data structure.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple, Union
from enum import Enum


class TrackState(str, Enum):
    NEW = "new"
    TRACKED = "tracked"
    LOST = "lost"
    REMOVED = "removed"


@dataclass
class TrackedObject:
    """Individual tracked object entity maintained across frames."""
    track_id: int
    class_name: str
    bbox: List[float]               # Current [x1, y1, x2, y2]
    confidence: float
    frame_idx: int
    timestamp: float
    state: TrackState = TrackState.NEW
    team: Optional[str] = None      # 'team_a', 'team_b', 'referee', 'goalkeeper', 'unknown'
    history: List[Tuple[float, float]] = field(default_factory=list)  # [(cx, cy), ...]
    start_frame: int = 0
    hits: int = 1
    time_since_update: int = 0

    # Layer B: Persistent match re-identification
    persistent_id: Optional[str] = None
    persistent_confidence: float = 1.0
    persistent_level: str = "high"   # 'high', 'medium', 'low'

    # Layer C: Human-readable broadcast display number (e.g. 'P01', 'R01', '1'...)
    display_id: Optional[Union[int, str]] = None
    display_label: Optional[str] = None

    # Speed & Distance telemetry (calibrated or image space)
    speed_instant: float = 0.0
    speed_unit: str = "px/s"
    distance_cumulative: float = 0.0
    distance_unit: str = "px"
    is_calibrated: bool = False

    @property
    def center(self) -> Tuple[float, float]:
        return ((self.bbox[0] + self.bbox[2]) / 2.0, (self.bbox[1] + self.bbox[3]) / 2.0)

    @property
    def bottom_center(self) -> Tuple[float, float]:
        """Pitch contact point."""
        return ((self.bbox[0] + self.bbox[2]) / 2.0, float(self.bbox[3]))

    def to_dict(self) -> Dict[str, Any]:
        """Convert tracked object to serializable dictionary."""
        return {
            "track_id": self.track_id,
            "display_id": self.display_id,
            "display_label": self.display_label,
            "persistent_id": self.persistent_id,
            "persistent_confidence": round(self.persistent_confidence, 3) if self.persistent_confidence is not None else 1.0,
            "persistent_level": self.persistent_level,
            "class_name": self.class_name,
            "bbox": [round(c, 2) for c in self.bbox],
            "confidence": round(self.confidence, 4) if self.confidence is not None else 0.0,
            "frame_idx": self.frame_idx,
            "timestamp": round(self.timestamp, 3) if self.timestamp is not None else 0.0,
            "state": self.state.value,
            "team": self.team,
            "speed_instant": round(self.speed_instant, 2) if self.speed_instant is not None else None,
            "speed_unit": self.speed_unit,
            "distance_cumulative": round(self.distance_cumulative, 1) if self.distance_cumulative is not None else None,
            "distance_unit": self.distance_unit,
            "is_calibrated": self.is_calibrated,
            "center": [round(c, 2) for c in self.center],
            "bottom_center": [round(c, 2) for c in self.bottom_center],
            "history_length": len(self.history),
        }


class BaseTracker(ABC):
    """Abstract interface for multi-object tracking."""

    @abstractmethod
    def update(
        self,
        detections: List[Any],
        frame_idx: int,
        timestamp: float
    ) -> List[TrackedObject]:
        """
        Update tracker with new frame detections.
        
        Returns:
            List of currently active TrackedObject instances.
        """
        pass

    @abstractmethod
    def reset(self) -> None:
        """Reset all tracking states."""
        pass
