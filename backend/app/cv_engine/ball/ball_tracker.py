"""
Ball tracker maintaining continuous trajectory, Kalman-filtered smoothing, and possession proximity.
"""
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
import numpy as np
import cv2

from ..detection.detector_interface import Detection
from ..tracking.tracker_interface import TrackedObject
from ..utilities.geometry import euclidean_distance


@dataclass
class BallPoint:
    """Single point in the ball's trajectory."""
    frame_idx: int
    timestamp: float
    x: float
    y: float
    confidence: float
    is_detected: bool  # True if directly detected, False if predicted/interpolated
    bbox: Optional[List[float]] = None
    closest_player_id: Optional[int] = None
    closest_player_distance: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "frame_idx": self.frame_idx,
            "timestamp": round(self.timestamp, 3) if self.timestamp is not None else 0.0,
            "x": round(self.x, 2) if self.x is not None else 0.0,
            "y": round(self.y, 2) if self.y is not None else 0.0,
            "confidence": round(self.confidence, 4) if self.confidence is not None else 0.0,
            "is_detected": self.is_detected,
            "bbox": [round(c, 2) if c is not None else 0.0 for c in self.bbox] if self.bbox else None,
            "closest_player_id": self.closest_player_id,
            "closest_player_distance": (
                round(self.closest_player_distance, 1)
                if self.closest_player_distance is not None
                else None
            ),
        }


class BallTracker:
    """
    Maintains continuous ball state, Kalman-filtered smoothing, trajectory interpolation,
    and dynamic player proximity modeling for soccer analytics.
    """

    def __init__(
        self,
        max_missed_frames: int = 12,
        possession_dist_thresh: float = 65.0,
        max_jump_dist: float = 220.0,
    ):
        self.max_missed_frames = max_missed_frames
        self.possession_dist_thresh = possession_dist_thresh
        self.max_jump_dist = max_jump_dist

        self.trajectory: List[BallPoint] = []
        self.current_pos: Optional[Tuple[float, float]] = None
        self.last_detected_pos: Optional[Tuple[float, float]] = None
        self.missed_frames: int = 0
        self.velocity: Tuple[float, float] = (0.0, 0.0)

        # 2D Kinematic Kalman Filter: state [x, y, vx, vy] -> measurement [x, y]
        self.kf: cv2.KalmanFilter = cv2.KalmanFilter(4, 2)
        self._kf_initialized: bool = False
        self._init_kalman()

    def _init_kalman(self) -> None:
        """Initialize constant-velocity Kalman Filter matrices."""
        self.kf.measurementMatrix = np.array(
            [[1.0, 0.0, 0.0, 0.0],
             [0.0, 1.0, 0.0, 0.0]],
            dtype=np.float32,
        )
        self.kf.transitionMatrix = np.array(
            [[1.0, 0.0, 1.0, 0.0],
             [0.0, 1.0, 0.0, 1.0],
             [0.0, 0.0, 1.0, 0.0],
             [0.0, 0.0, 0.0, 1.0]],
            dtype=np.float32,
        )
        # Process noise covariance: allows acceleration and sudden directional kicks
        self.kf.processNoiseCov = np.eye(4, dtype=np.float32) * 0.05
        self.kf.processNoiseCov[2, 2] = 0.50
        self.kf.processNoiseCov[3, 3] = 0.50

        # Measurement noise covariance: small uncertainty around YOLO detector center
        self.kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * 0.15
        self.kf.errorCovPost = np.eye(4, dtype=np.float32) * 1.0
        self._kf_initialized = False

    def reset(self) -> None:
        """Reset ball tracking state."""
        self.trajectory.clear()
        self.current_pos = None
        self.last_detected_pos = None
        self.missed_frames = 0
        self.velocity = (0.0, 0.0)
        self._init_kalman()

    def get_predicted_position(self) -> Optional[Tuple[float, float]]:
        """
        Return the expected ball position in the upcoming frame for detector candidate gating.
        """
        if self.current_pos is None or self.missed_frames >= self.max_missed_frames:
            return None

        if self._kf_initialized and self.kf is not None:
            pred_x = float(self.kf.statePost[0, 0] + self.kf.statePost[2, 0])
            pred_y = float(self.kf.statePost[1, 0] + self.kf.statePost[3, 0])
            return (pred_x, pred_y)
        elif self.current_pos is not None:
            return (self.current_pos[0] + self.velocity[0], self.current_pos[1] + self.velocity[1])
        return None

    def update(
        self,
        candidate: Optional[Detection],
        frame_idx: int,
        timestamp: float,
        active_players: Optional[List[TrackedObject]] = None,
    ) -> Optional[BallPoint]:
        """
        Update ball tracker with candidate detection or extrapolate with Kalman prediction.
        """
        closest_id = None
        min_dist = None

        if self._kf_initialized:
            # Predict next kinematic state
            pred = self.kf.predict()
            pred_x = float(pred[0, 0])
            pred_y = float(pred[1, 0])

            if candidate is not None:
                cx, cy = candidate.center
                jump_dist = float(np.hypot(cx - pred_x, cy - pred_y))

                # Gating: associate if within plausible displacement or strong direct confidence
                if jump_dist <= self.max_jump_dist or candidate.confidence >= 0.55:
                    meas = np.array([[cx], [cy]], dtype=np.float32)
                    corrected = self.kf.correct(meas)
                    new_x = float(corrected[0, 0])
                    new_y = float(corrected[1, 0])
                    self.velocity = (float(corrected[2, 0]), float(corrected[3, 0]))

                    self.current_pos = (new_x, new_y)
                    self.last_detected_pos = (cx, cy)
                    self.missed_frames = 0
                    is_detected = True
                    conf = candidate.confidence
                    bbox = list(candidate.bbox)
                else:
                    # Candidate was an impossible jump (false positive); coast on Kalman prediction
                    self.missed_frames += 1
                    if self.missed_frames <= self.max_missed_frames:
                        # Slight velocity damping during occlusion
                        self.kf.statePost[2, 0] *= 0.92
                        self.kf.statePost[3, 0] *= 0.92
                        self.current_pos = (pred_x, pred_y)
                        self.velocity = (float(pred[2, 0]), float(pred[3, 0]))
                        is_detected = False
                        conf = max(0.05, 0.5 * (1.0 - (self.missed_frames / self.max_missed_frames)))
                        bbox = None
                    else:
                        self.current_pos = None
                        self._kf_initialized = False
                        return None
            else:
                # Occluded/missed: extrapolate position using Kalman filter
                self.missed_frames += 1
                if self.missed_frames <= self.max_missed_frames:
                    self.kf.statePost[2, 0] *= 0.92
                    self.kf.statePost[3, 0] *= 0.92
                    self.current_pos = (pred_x, pred_y)
                    self.velocity = (float(pred[2, 0]), float(pred[3, 0]))
                    is_detected = False
                    conf = max(0.05, 0.5 * (1.0 - (self.missed_frames / self.max_missed_frames)))
                    bbox = None
                else:
                    self.current_pos = None
                    self._kf_initialized = False
                    return None
        else:
            # First initialization or re-initialization after long loss
            if candidate is not None:
                cx, cy = candidate.center
                self.kf.statePost = np.array([[cx], [cy], [0.0], [0.0]], dtype=np.float32)
                self.kf.errorCovPost = np.eye(4, dtype=np.float32) * 1.0
                self._kf_initialized = True

                self.current_pos = (cx, cy)
                self.last_detected_pos = (cx, cy)
                self.missed_frames = 0
                self.velocity = (0.0, 0.0)
                is_detected = True
                conf = candidate.confidence
                bbox = list(candidate.bbox)
            else:
                return None

        # Calculate nearest player proximity for possession
        if self.current_pos is not None and active_players:
            for p in active_players:
                p_foot = p.bottom_center
                d = euclidean_distance(self.current_pos, p_foot)
                if min_dist is None or d < min_dist:
                    min_dist = d
                    closest_id = p.track_id

        point = BallPoint(
            frame_idx=frame_idx,
            timestamp=timestamp,
            x=self.current_pos[0],
            y=self.current_pos[1],
            confidence=conf,
            is_detected=is_detected,
            bbox=bbox,
            closest_player_id=closest_id if (min_dist is not None and min_dist <= self.possession_dist_thresh) else None,
            closest_player_distance=min_dist,
        )
        self.trajectory.append(point)
        return point

    def get_recent_positions(self, n: int = 14) -> List[Tuple[float, float, bool]]:
        """Return the last n ball positions as (x, y, is_detected)."""
        return [(p.x, p.y, p.is_detected) for p in self.trajectory[-n:]]

    def get_recent_trajectory(self, n: int = 14) -> List[Dict[str, Any]]:
        """Return the last n trajectory points with frame indices and metadata."""
        return [
            {
                "x": p.x,
                "y": p.y,
                "is_detected": p.is_detected,
                "frame_idx": p.frame_idx,
                "confidence": p.confidence,
            }
            for p in self.trajectory[-n:]
        ]

    def get_summary(self) -> Dict[str, Any]:
        """Return summary of ball detection continuity."""
        total_points = len(self.trajectory)
        detected_points = sum(1 for p in self.trajectory if p.is_detected)

        possession_counts: Dict[int, int] = {}
        for p in self.trajectory:
            if p.closest_player_id is not None:
                pid = p.closest_player_id
                possession_counts[pid] = possession_counts.get(pid, 0) + 1

        return {
            "total_tracked_points": total_points,
            "detected_points": detected_points,
            "interpolated_points": total_points - detected_points,
            "detection_rate": round(detected_points / total_points, 3) if total_points > 0 else 0.0,
            "player_possession_frame_counts": possession_counts,
        }
