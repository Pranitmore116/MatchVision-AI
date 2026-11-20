"""
Player Display Identity System.
Decouples internal tracker IDs and Persistent Re-ID identities from clean, human-readable display numbers (1, 2, 3...).
Ensures players on broadcast video have stable, sequential jersey numbers throughout the entire match.
"""
from typing import Dict, Optional, Set, List, Any
from .tracker_interface import TrackedObject
from ..utilities.logging_utils import get_cv_logger

logger = get_cv_logger("display_identity")


class DisplayIdentityManager:
    """
    Manages stable, sequential, 1-based display numbers (1, 2, 3...) for football match participants.
    Decouples raw internal ByteTrack IDs (e.g. #149) from what viewers see on screen.
    """

    def __init__(self, start_number: int = 1):
        self.start_number = start_number
        self._next_display_num = start_number
        
        # persistent_id (e.g. 'P01') -> display_number (e.g. 1)
        self.persistent_to_display: Dict[str, int] = {}
        # track_id (int) -> display_number (int)
        self.track_to_display: Dict[int, int] = {}
        # Track active display numbers currently visible in the active frame to avoid collisions
        self.used_numbers: Set[int] = set()

    def reset(self) -> None:
        """Reset allocations between analysis runs."""
        self._next_display_num = self.start_number
        self.persistent_to_display.clear()
        self.track_to_display.clear()
        self.used_numbers.clear()

    def assign_display_identities(self, tracks: List[TrackedObject], frame_idx: Optional[int] = None) -> None:
        """
        Assign readable display identifiers (P01, P02 for players; R01, R02 for referees)
        to all active tracked objects, maintaining transparent linkage to persistent match identities.
        """
        for t in tracks:
            disp_label: str = ""

            # Priority 1: Persistent match Re-ID identity (e.g. P01, R01, U01)
            if t.persistent_id:
                disp_label = t.persistent_id
                self.persistent_to_display[t.persistent_id] = disp_label
                self.track_to_display[t.track_id] = disp_label

            # Priority 2: Existing track ID mapping
            elif t.track_id in self.track_to_display:
                disp_label = str(self.track_to_display[t.track_id])

            # Priority 3: Allocate readable identity based on class/team
            else:
                if t.class_name == "referee" or t.team == "referee":
                    disp_label = f"R{self._next_display_num:02d}"
                else:
                    disp_label = f"P{self._next_display_num:02d}"
                self._next_display_num += 1
                self.track_to_display[t.track_id] = disp_label

            t.display_id = disp_label
            t.display_label = disp_label

    def get_display_number(self, track_id: int, persistent_id: Optional[str] = None) -> int:
        """Query display number for an entity."""
        if persistent_id and persistent_id in self.persistent_to_display:
            return self.persistent_to_display[persistent_id]
        if track_id in self.track_to_display:
            return self.track_to_display[track_id]
        return self._next_display_num

    def get_summary(self) -> Dict[str, Any]:
        """Export mapping summary for result serialization."""
        return {
            "total_assigned_display_numbers": len(self.track_to_display),
            "persistent_mapping": self.persistent_to_display,
            "track_mapping": {str(k): v for k, v in self.track_to_display.items()},
        }
