"""
Field-aware pitch filtering and spectator suppression for MatchVision AI.
Differentiates active pitch players from grandstand spectators, coaching staff, and stadium crowd.
"""
from typing import List, Tuple, Optional, Dict, Any
import cv2
import numpy as np

from ..detection.detector_interface import Detection
from ..config import cv_settings
from ..utilities.logging_utils import get_cv_logger

logger = get_cv_logger("field_filter")


class FieldFilter:
    """
    Combines green-pitch color segmentation, ground-contact foot positioning,
    and anthropomorphic aspect ratio checks to eliminate audience and spectator false-positives.
    """

    def __init__(
        self,
        min_aspect_ratio: float = 0.70,
        max_aspect_ratio: float = 5.2,
        pitch_margin_px: int = 25,
    ):
        self.min_aspect_ratio = min_aspect_ratio
        self.max_aspect_ratio = max_aspect_ratio
        self.pitch_margin_px = pitch_margin_px

        self._cached_mask: Optional[np.ndarray] = None
        self._cached_frame_shape: Optional[Tuple[int, int]] = None
        self._cached_field_hull: Optional[np.ndarray] = None
        self._frames_since_mask_calc: int = 999

    def reset(self) -> None:
        """Reset cached mask state between jobs."""
        self._cached_mask = None
        self._cached_frame_shape = None
        self._cached_field_hull = None
        self._frames_since_mask_calc = 999

    def compute_field_mask(self, frame: np.ndarray, force_refresh: bool = False) -> np.ndarray:
        """
        Compute binary mask of the green soccer pitch using high-fidelity HSV turf segmentation.
        Distinguishes saturated natural grass from low-saturation concrete sidelines, benches, and grandstands.
        Caches the field boundary across frames to eliminate expensive per-frame morphology overhead.
        """
        h, w = frame.shape[:2]
        
        # Use cached pitch mask if recent and dimensions match
        if (
            not force_refresh
            and self._cached_mask is not None
            and self._cached_frame_shape == (h, w)
            and self._frames_since_mask_calc < 20
        ):
            self._frames_since_mask_calc += 1
            return self._cached_mask

        self._frames_since_mask_calc = 0
        
        # Downsample for rapid mask computation
        scale = 0.5
        small = cv2.resize(frame, (0, 0), fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)

        # Soccer pitch grass has high chroma/saturation (>50); concrete and spectator stands are desaturated (<45)
        lower_green = np.array([30, 52, 40], dtype=np.uint8)
        upper_green = np.array([88, 255, 255], dtype=np.uint8)
        green_mask = cv2.inRange(hsv, lower_green, upper_green)

        # Morphological closing to bridge painted field lines and penalty boxes
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (17, 17))
        closed = cv2.morphologyEx(green_mask, cv2.MORPH_CLOSE, kernel)

        # Find pitch contours and select the dominant field polygon
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        field_mask_small = np.zeros_like(closed)

        if contours:
            largest = max(contours, key=cv2.contourArea)
            # If largest contour is substantial (> 10% of frame), it represents the playing surface
            if cv2.contourArea(largest) > (small.shape[0] * small.shape[1] * 0.10):
                # Smooth outer polygon boundary
                peri = cv2.arcLength(largest, True)
                approx = cv2.approxPolyDP(largest, 0.004 * peri, True)
                cv2.drawContours(field_mask_small, [approx], -1, 255, -1)
            elif cv2.contourArea(largest) > (small.shape[0] * small.shape[1] * 0.02):
                cv2.drawContours(field_mask_small, [largest], -1, 255, -1)
        else:
            # Close-up/non-pitch shot: restrict fallback only if overall turf pixels exist
            green_ratio = float(np.count_nonzero(green_mask)) / max(1, green_mask.size)
            if green_ratio > 0.08:
                field_mask_small[int(small.shape[0] * 0.25) : int(small.shape[0] * 0.92), :] = 255

        # Upscale mask back to original resolution
        field_mask = cv2.resize(field_mask_small, (w, h), interpolation=cv2.INTER_NEAREST)
        self._cached_mask = field_mask
        self._cached_frame_shape = (h, w)
        return field_mask

    def filter_and_classify_detections(
        self,
        detections: List[Detection],
        frame: np.ndarray,
        strict_pitch_check: bool = True,
        force_mask_refresh: bool = False,
    ) -> Tuple[List[Detection], List[Detection]]:
        """
        Partition detections into:
          1. valid_soccer_candidates (pitch players, referees, goalkeepers, and ball)
          2. rejected_or_spectator_candidates (audience, off-pitch staff, or unknown objects)
          
        Returns:
            (valid_detections, rejected_detections)
        """
        if not detections:
            return [], []

        h, w = frame.shape[:2]
        pitch_mask = self.compute_field_mask(frame, force_refresh=force_mask_refresh) if strict_pitch_check else None

        valid: List[Detection] = []
        rejected: List[Detection] = []

        # Calculate median height of person detections to establish reference scale
        person_heights = [
            d.bbox[3] - d.bbox[1] for d in detections
            if d.class_name in ("player", "goalkeeper", "referee")
        ]
        median_h = float(np.median(person_heights)) if person_heights else 60.0

        for d in detections:
            # Ball detections bypass human aspect ratio/pitch rules
            if d.class_name == "ball":
                valid.append(d)
                continue

            x1, y1, x2, y2 = d.bbox
            bw = x2 - x1
            bh = y2 - y1

            # 1. Anthropomorphic Aspect Ratio Check for Human Outfield Players
            aspect_ratio = bh / max(1.0, bw)
            if aspect_ratio < self.min_aspect_ratio or aspect_ratio > self.max_aspect_ratio:
                # Seated spectators, crowd clusters, or banner artifacts
                d.class_name = "unknown"
                rejected.append(d)
                continue

            # 2. Extreme Scale Outlier Check
            # Allow distant players in wide stadium shots (down to 10px / 0.12x median)
            if bh < max(10.0, median_h * 0.12) or bh > (median_h * 4.5):
                d.class_name = "unknown"
                rejected.append(d)
                continue

            # 3. Ground Contact Foot Plausibility
            # Player's feet must touch the field surface, not mid-air in the upper grandstands
            foot_x = int(np.clip((x1 + x2) / 2.0, 0, w - 1))
            foot_y = int(np.clip(y2, 0, h - 1))

            if pitch_mask is not None:
                # Check pixel in pitch mask with a tolerance margin
                y_check_min = max(0, foot_y - self.pitch_margin_px)
                y_check_max = min(h, foot_y + self.pitch_margin_px)
                x_check_min = max(0, foot_x - self.pitch_margin_px)
                x_check_max = min(w, foot_x + self.pitch_margin_px)

                roi = pitch_mask[y_check_min:y_check_max, x_check_min:x_check_max]
                on_pitch = np.any(roi > 0)

                # Strict pitch constraint: If person feet are not on the green pitch surface,
                # they are off-pitch coaching staff, substitutes on the bench, or grandstand spectators
                if not on_pitch:
                    d.class_name = "unknown"
                    rejected.append(d)
                    continue

            # Valid pitch participant
            valid.append(d)

        return valid, rejected
