"""
Dedicated soccer ball detection and geometric candidate validation.
"""
from typing import List, Optional, Tuple
import numpy as np
from ..detection.detector_interface import Detection
from ..config import cv_settings


class BallDetector:
    """
    Validates ball candidates using geometric and kinematic constraints:
    aspect ratio, maximum bounding box dimension, confidence thresholds,
    and trajectory proximity gating.
    """

    def __init__(
        self,
        min_conf: float = cv_settings.BALL_CONF_THRESHOLD,
        min_dim: int = 4,
        max_dim: int = 70,
        max_aspect_ratio: float = 1.8,
    ):
        self.min_conf = min_conf
        self.min_dim = min_dim
        self.max_dim = max_dim
        self.max_aspect_ratio = max_aspect_ratio

    def get_valid_candidates(self, detections: List[Detection]) -> List[Detection]:
        """Filter detections for all geometrically valid ball candidates."""
        valid_balls: List[Detection] = []

        for d in detections:
            if d.class_name != "ball":
                continue

            if d.confidence < self.min_conf:
                continue

            w = d.bbox[2] - d.bbox[0]
            h = d.bbox[3] - d.bbox[1]

            if w < self.min_dim or h < self.min_dim:
                continue
            if w > self.max_dim or h > self.max_dim:
                continue

            # Ball must be roughly spherical (aspect ratio close to 1.0)
            aspect_ratio = max(w, h) / (min(w, h) + 1e-6)
            if aspect_ratio > self.max_aspect_ratio:
                continue

            valid_balls.append(d)

        return valid_balls

    def filter_ball_candidates(
        self,
        detections: List[Detection],
        predicted_pos: Optional[Tuple[float, float]] = None
    ) -> Optional[Detection]:
        """
        Filter detections for valid soccer balls and pick the optimal candidate.
        If predicted_pos is given, penalizes physically impossible teleport jumps.
        """
        valid_balls = self.get_valid_candidates(detections)
        if not valid_balls:
            return None

        if predicted_pos is None:
            # Return candidate with highest detection confidence
            valid_balls.sort(key=lambda b: b.confidence, reverse=True)
            return valid_balls[0]

        # Score candidates based on confidence and proximity to predicted trajectory
        px, py = predicted_pos
        best_cand: Optional[Detection] = None
        best_score = -1e9

        for b in valid_balls:
            cx, cy = b.center
            dist = float(np.hypot(cx - px, cy - py))

            # Gating: reject candidate if it exceeds maximum physical ball displacement per frame
            if dist > 200.0:
                continue

            # Gaussian spatial decay score combined with detection confidence
            spatial_penalty = float(np.exp(-(dist ** 2) / (2.0 * (60.0 ** 2))))
            score = b.confidence * (0.3 + 0.7 * spatial_penalty)

            if score > best_score:
                best_score = score
                best_cand = b

        # If all candidates were outside gate, fall back to highest confidence candidate if reasonably confident
        if best_cand is None:
            valid_balls.sort(key=lambda b: b.confidence, reverse=True)
            if valid_balls[0].confidence >= 0.40:
                return valid_balls[0]
            return None

        return best_cand
