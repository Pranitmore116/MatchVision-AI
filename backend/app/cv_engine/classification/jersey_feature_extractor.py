"""
Jersey color feature extraction from player bounding boxes.
"""
from typing import Optional, List, Tuple
import cv2
import numpy as np

from ..config import cv_settings


class JerseyFeatureExtractor:
    """
    Extracts dominant jersey colors while filtering out pitch grass, shorts, and hair.
    """

    def __init__(
        self,
        top_ratio: float = cv_settings.JERSEY_CROP_TOP_RATIO,
        bottom_ratio: float = cv_settings.JERSEY_CROP_BOTTOM_RATIO,
        width_ratio: float = cv_settings.JERSEY_CROP_WIDTH_RATIO,
    ):
        self.top_ratio = top_ratio
        self.bottom_ratio = bottom_ratio
        self.width_ratio = width_ratio

    def extract_jersey_crop(self, frame: np.ndarray, bbox: List[float]) -> Optional[np.ndarray]:
        """
        Crop the upper torso of the player where the jersey is most prominent.
        """
        x1, y1, x2, y2 = [int(v) for v in bbox]
        box_w = x2 - x1
        box_h = y2 - y1

        if box_w < 8 or box_h < 16:
            return None

        # Torso vertical bounds
        crop_y1 = int(y1 + box_h * self.top_ratio)
        crop_y2 = int(y1 + box_h * self.bottom_ratio)

        # Torso horizontal center margin
        margin_x = int(box_w * ((1.0 - self.width_ratio) / 2.0))
        crop_x1 = max(0, x1 + margin_x)
        crop_x2 = min(frame.shape[1], x2 - margin_x)

        if crop_y2 <= crop_y1 or crop_x2 <= crop_x1:
            return None

        crop = frame[crop_y1:crop_y2, crop_x1:crop_x2]
        return crop if crop.size > 0 else None

    def get_dominant_jersey_color(self, crop: np.ndarray) -> Optional[np.ndarray]:
        """
        Extract dominant non-green RGB color from the jersey crop.
        Returns 3-element float array in RGB [0-255].
        """
        if crop is None or crop.size == 0:
            return None

        # Convert to HSV to filter out green pitch grass
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        
        # Pitch grass green mask in HSV: Hue in [35, 85], Saturation > 40
        green_mask = cv2.inRange(hsv, (35, 40, 40), (85, 255, 255))
        non_green_mask = cv2.bitwise_not(green_mask)

        # Non-green pixels in RGB
        rgb_crop = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        pixels = rgb_crop[non_green_mask > 0]

        if len(pixels) < 20:
            # If almost all green was masked out (e.g. green goalkeeper jersey), use all pixels
            pixels = rgb_crop.reshape(-1, 3)

        if len(pixels) < 10:
            return None

        # Return mean or median color of dominant jersey pixels
        median_color = np.median(pixels, axis=0).astype(np.float32)
        return median_color
