"""
Standard Football Pitch geometric specification and landmark coordinate catalog.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Any, Optional


@dataclass
class FootballPitch:
    """
    Standard FIFA football pitch geometry specification in metric coordinates.
    Standard coordinates:
      X: 0.0 to length (default 105.0 m) along touchline
      Y: 0.0 to width (default 68.0 m) along goal-line
    Origin (0,0) is at top-left corner (from broadcast perspective).
    """
    length: float = 105.0
    width: float = 68.0

    @property
    def center_spot(self) -> Tuple[float, float]:
        return (self.length / 2.0, self.width / 2.0)

    @property
    def center_circle_radius(self) -> float:
        return 9.15

    @property
    def penalty_spot_distance(self) -> float:
        return 11.0

    @property
    def penalty_area_length(self) -> float:
        return 16.5

    @property
    def penalty_area_width(self) -> float:
        return 40.32

    @property
    def goal_area_length(self) -> float:
        return 5.5

    @property
    def goal_area_width(self) -> float:
        return 18.32

    def get_standard_landmarks(self) -> Dict[str, Dict[str, Any]]:
        """
        Returns reference dictionary of key pitch intersection points in metric coordinates.
        These serve as target correspondences for homography calibration.
        """
        mid_x = self.length / 2.0
        mid_y = self.width / 2.0
        pen_top = mid_y - (self.penalty_area_width / 2.0)
        pen_bot = mid_y + (self.penalty_area_width / 2.0)
        goal_top = mid_y - (self.goal_area_width / 2.0)
        goal_bot = mid_y + (self.goal_area_width / 2.0)

        return {
            # Corners
            "corner_top_left": {"x": 0.0, "y": 0.0, "name": "Top-Left Corner", "category": "boundary"},
            "corner_bottom_left": {"x": 0.0, "y": self.width, "name": "Bottom-Left Corner", "category": "boundary"},
            "corner_top_right": {"x": self.length, "y": 0.0, "name": "Top-Right Corner", "category": "boundary"},
            "corner_bottom_right": {"x": self.length, "y": self.width, "name": "Bottom-Right Corner", "category": "boundary"},

            # Halfway Line
            "halfway_top": {"x": mid_x, "y": 0.0, "name": "Halfway Line Top", "category": "halfway"},
            "halfway_bottom": {"x": mid_x, "y": self.width, "name": "Halfway Line Bottom", "category": "halfway"},
            "center_spot": {"x": mid_x, "y": mid_y, "name": "Center Spot", "category": "center"},
            "center_circle_top": {"x": mid_x, "y": mid_y - self.center_circle_radius, "name": "Center Circle Top", "category": "center"},
            "center_circle_bottom": {"x": mid_x, "y": mid_y + self.center_circle_radius, "name": "Center Circle Bottom", "category": "center"},

            # Left Penalty & Goal Area (Team A defending)
            "penalty_area_top_left": {"x": self.penalty_area_length, "y": pen_top, "name": "Left Penalty Box Top", "category": "penalty_left"},
            "penalty_area_bottom_left": {"x": self.penalty_area_length, "y": pen_bot, "name": "Left Penalty Box Bottom", "category": "penalty_left"},
            "penalty_spot_left": {"x": self.penalty_spot_distance, "y": mid_y, "name": "Left Penalty Spot", "category": "penalty_left"},
            "goal_area_top_left": {"x": self.goal_area_length, "y": goal_top, "name": "Left 6-Yard Box Top", "category": "goal_left"},
            "goal_area_bottom_left": {"x": self.goal_area_length, "y": goal_bot, "name": "Left 6-Yard Box Bottom", "category": "goal_left"},

            # Right Penalty & Goal Area (Team B defending)
            "penalty_area_top_right": {"x": self.length - self.penalty_area_length, "y": pen_top, "name": "Right Penalty Box Top", "category": "penalty_right"},
            "penalty_area_bottom_right": {"x": self.length - self.penalty_area_length, "y": pen_bot, "name": "Right Penalty Box Bottom", "category": "penalty_right"},
            "penalty_spot_right": {"x": self.length - self.penalty_spot_distance, "y": mid_y, "name": "Right Penalty Spot", "category": "penalty_right"},
            "goal_area_top_right": {"x": self.length - self.goal_area_length, "y": goal_top, "name": "Right 6-Yard Box Top", "category": "goal_right"},
            "goal_area_bottom_right": {"x": self.length - self.goal_area_length, "y": goal_bot, "name": "Right 6-Yard Box Bottom", "category": "goal_right"},
        }

    def get_pitch_zone(self, x: float, y: float) -> str:
        """
        Classifies metric pitch coordinate into a 9-zone tactical grid (3x3):
        Longitudinal: Defensive Third (Left), Middle Third, Attacking Third (Right)
        Lateral: Left Flank, Central Channel, Right Flank
        """
        third_x = self.length / 3.0
        third_y = self.width / 3.0

        if x < third_x:
            lon = "Defensive Third"
        elif x < 2 * third_x:
            lon = "Middle Third"
        else:
            lon = "Attacking Third"

        if y < third_y:
            lat = "Left Wing"
        elif y < 2 * third_y:
            lat = "Center Channel"
        else:
            lat = "Right Wing"

        return f"{lon} ({lat})"

    def is_inside_pitch(self, x: float, y: float, margin: float = 2.0) -> bool:
        """Check if coordinates fall inside pitch boundaries (with optional tolerance)."""
        return (-margin <= x <= self.length + margin) and (-margin <= y <= self.width + margin)


default_pitch = FootballPitch()
