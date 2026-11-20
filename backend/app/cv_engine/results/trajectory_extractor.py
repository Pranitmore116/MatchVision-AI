"""
Trajectory extraction, smoothing, and movement metrics computation.
"""
from typing import List, Dict, Any, Tuple
import numpy as np

from ..tracking.tracker_interface import TrackedObject
from ..utilities.geometry import euclidean_distance


class TrajectoryExtractor:
    """
    Extracts movement paths, calculates path lengths, and extracts spatial coordinates.
    """

    @staticmethod
    def extract_track_trajectory(history: List[Tuple[float, float]], fps: float = 25.0) -> Dict[str, Any]:
        """
        Calculate distance, velocity estimates, and smoothed positions from a coordinate sequence.
        """
        if not history:
            return {
                "points": [],
                "total_pixel_distance": 0.0,
                "average_velocity_px_s": 0.0,
                "max_velocity_px_s": 0.0,
            }

        points = [{"x": round(p[0], 1), "y": round(p[1], 1)} for p in history]
        
        total_dist = 0.0
        velocities = []
        dt = 1.0 / max(1.0, fps)

        for i in range(1, len(history)):
            dist = euclidean_distance(history[i - 1], history[i])
            total_dist += dist
            v = dist / dt
            velocities.append(v)

        avg_v = sum(velocities) / len(velocities) if velocities else 0.0
        max_v = max(velocities) if velocities else 0.0

        return {
            "points": points,
            "total_pixel_distance": round(total_dist, 1),
            "average_velocity_px_s": round(avg_v, 1),
            "max_velocity_px_s": round(max_v, 1),
        }
