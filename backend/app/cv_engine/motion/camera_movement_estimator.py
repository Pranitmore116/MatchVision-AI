"""
Camera movement compensation using Lucas-Kanade sparse optical flow on background features.
Separates global camera panning/tilting from true football player movement on the pitch.
"""
from typing import List, Tuple, Optional
import cv2
import numpy as np

from ..utilities.logging_utils import get_cv_logger

logger = get_cv_logger("camera_motion")


class CameraMovementEstimator:
    """
    Tracks static background pitch and stadium features across video frames to estimate
    global camera displacement (pan/tilt) and detect broadcast camera cuts.
    """

    def __init__(
        self,
        max_features: int = 200,
        quality_level: float = 0.03,
        min_distance: float = 12.0,
        min_tracked_points: int = 25,
        cut_displacement_thresh: float = 85.0,
    ):
        self.max_features = max_features
        self.quality_level = quality_level
        self.min_distance = min_distance
        self.min_tracked_points = min_tracked_points
        self.cut_displacement_thresh = cut_displacement_thresh

        self.prev_gray: Optional[np.ndarray] = None
        self.prev_hist: Optional[np.ndarray] = None
        self.prev_tiny_gray: Optional[np.ndarray] = None
        self.prev_points: Optional[np.ndarray] = None
        self.accumulated_x: float = 0.0
        self.accumulated_y: float = 0.0
        self.current_dx: float = 0.0
        self.current_dy: float = 0.0
        self.is_cut: bool = False

    def reset(self) -> None:
        """Reset motion state between jobs or videos."""
        self.prev_gray = None
        self.prev_hist = None
        self.prev_tiny_gray = None
        self.prev_points = None
        self.accumulated_x = 0.0
        self.accumulated_y = 0.0
        self.current_dx = 0.0
        self.current_dy = 0.0
        self.is_cut = False

    def _create_background_mask(self, frame_shape: Tuple[int, int], player_bboxes: List[List[float]]) -> np.ndarray:
        """Create mask covering background and excluding dynamic player bounding boxes."""
        h, w = frame_shape[:2]
        mask = np.ones((h, w), dtype=np.uint8) * 255

        # Mask top 5% (scorebug / station watermark) and bottom 4%
        mask[: int(h * 0.05), :] = 0
        mask[int(h * 0.96) :, :] = 0

        # Mask out player boxes with padding so player limbs don't contaminate background motion
        for bbox in player_bboxes:
            x1 = max(0, int(bbox[0] - 8))
            y1 = max(0, int(bbox[1] - 8))
            x2 = min(w, int(bbox[2] + 8))
            y2 = min(h, int(bbox[3] + 8))
            mask[y1:y2, x1:x2] = 0

        return mask

    def estimate_frame_movement(
        self,
        frame: np.ndarray,
        player_bboxes: Optional[List[List[float]]] = None,
    ) -> Tuple[float, float, bool]:
        """
        Estimate camera displacement between previous and current frame.
        
        Args:
            frame: Current BGR video frame.
            player_bboxes: List of [x1, y1, x2, y2] player bounding boxes to mask out.
            
        Returns:
            (dx, dy, is_camera_cut): Frame delta x, delta y, and whether a cut was detected.
        """
        # Efficient downsampling for 4x faster optical flow on CPU
        scale = 0.5
        gray_full = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray_full, (0, 0), fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        bboxes = [[b[0] * scale, b[1] * scale, b[2] * scale, b[3] * scale] for b in (player_bboxes or [])]
        mask = self._create_background_mask(gray.shape, bboxes)

        # Visual shot-cut detection via 16x16 HSV histogram correlation + 64x36 intensity MAD
        # Prevents false cuts on low-texture green grass close-ups while catching true broadcast cuts
        small_bgr = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
        small_hsv = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2HSV)
        curr_hist = cv2.calcHist([small_hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
        cv2.normalize(curr_hist, curr_hist)
        curr_tiny_gray = cv2.resize(gray, (64, 36), interpolation=cv2.INTER_AREA).astype(np.float32)

        if self.prev_gray is None or self.prev_points is None:
            # First frame initialization
            self.prev_gray = gray
            self.prev_hist = curr_hist
            self.prev_tiny_gray = curr_tiny_gray
            self.prev_points = cv2.goodFeaturesToTrack(
                gray,
                maxCorners=self.max_features,
                qualityLevel=self.quality_level,
                minDistance=max(4, int(self.min_distance * scale)),
                mask=mask,
            )
            self.current_dx = 0.0
            self.current_dy = 0.0
            self.is_cut = False
            return 0.0, 0.0, False

        hist_corr = (
            float(cv2.compareHist(self.prev_hist, curr_hist, cv2.HISTCMP_CORREL))
            if self.prev_hist is not None
            else 1.0
        )
        frame_mad = (
            float(np.mean(np.abs(curr_tiny_gray - self.prev_tiny_gray)))
            if self.prev_tiny_gray is not None
            else 0.0
        )
        visual_cut = (hist_corr < 0.84) or (frame_mad > 30.0)

        # Compute Lucas-Kanade optical flow on background points
        new_points, status, _ = cv2.calcOpticalFlowPyrLK(
            self.prev_gray,
            gray,
            self.prev_points,
            None,
            winSize=(15, 15),
            maxLevel=2,
            criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, 0.02),
        )

        good_prev = []
        good_curr = []

        if status is not None and new_points is not None:
            for s, p_old, p_new in zip(status.ravel(), self.prev_points, new_points):
                if s == 1:
                    good_prev.append(p_old.ravel())
                    good_curr.append(p_new.ravel())

        good_prev_arr = np.array(good_prev)
        good_curr_arr = np.array(good_curr)

        if visual_cut:
            self.is_cut = True
            self.current_dx = 0.0
            self.current_dy = 0.0
            logger.info(f"Camera cut detected (hist_corr={hist_corr:.2f}, mad={frame_mad:.1f}).")
        elif len(good_curr_arr) < max(8, self.min_tracked_points // 2):
            # Low texture (e.g., turf close-up or zoom) without visual cut -> zero shift, not a shot cut
            self.is_cut = False
            self.current_dx = 0.0
            self.current_dy = 0.0
        else:
            diffs = good_curr_arr - good_prev_arr
            # Robust median displacement mapped back to original resolution scale
            dx = float(np.median(diffs[:, 0])) / scale
            dy = float(np.median(diffs[:, 1])) / scale

            displacement = float(np.hypot(dx, dy))
            if displacement > self.cut_displacement_thresh:
                # Sudden displacement jump
                self.is_cut = True
                self.current_dx = 0.0
                self.current_dy = 0.0
                logger.info(f"Camera cut detected: displacement jump {displacement:.1f}px exceeds threshold.")
            else:
                self.is_cut = False
                self.current_dx = dx
                self.current_dy = dy
                self.accumulated_x += dx
                self.accumulated_y += dy

        # Refresh feature points for the next frame
        refreshed_pts = cv2.goodFeaturesToTrack(
            gray,
            maxCorners=self.max_features,
            qualityLevel=self.quality_level,
            minDistance=max(4, int(self.min_distance * scale)),
            mask=mask,
        )

        self.prev_gray = gray
        self.prev_hist = curr_hist
        self.prev_tiny_gray = curr_tiny_gray
        self.prev_points = refreshed_pts
        return self.current_dx, self.current_dy, self.is_cut
