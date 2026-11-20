"""
Individual player analytics engine: trajectory extraction, distance, speed, movement intensity, and comparison.
Powered by the central PhysicalMeasurementService.
"""
from typing import Dict, List, Any, Optional, Tuple, Union
import numpy as np

from ..pitch.homography import HomographyTransformer
from ..pitch.pitch_model import FootballPitch, default_pitch
from app.services.physical_measurement_service import (
    physical_measurement_service,
    CalibrationValidationResult,
)


class PlayerAnalyticsEngine:
    """
    Computes individual player metrics from raw CV tracking frames.
    Consumes the unified physical measurement service:
    - Calibrated physical units: distance in meters (m), speeds in km/h, SI speed in m/s.
    - Uncalibrated fallback: explicitly labeled image-space diagnostics (px, px/s).
    """

    def __init__(
        self,
        pitch: Optional[FootballPitch] = None,
        max_valid_speed_ms: float = 11.5,
        gap_threshold_seconds: float = 1.5,
        smoothing_window: int = 5,
    ):
        self.pitch = pitch or default_pitch
        self.transformer = HomographyTransformer(self.pitch)
        self.max_valid_speed_ms = max_valid_speed_ms
        self.gap_threshold_seconds = gap_threshold_seconds
        self.smoothing_window = smoothing_window

    def analyze_players(
        self,
        frames: List[Dict[str, Any]],
        homography_matrix: Optional[Union[List[float], np.ndarray]] = None,
        fps: float = 25.0,
    ) -> Dict[str, Any]:
        """
        Extract player profiles and trajectories from sequence of analyzed video frames.

        Args:
            frames: List of frame records produced by CV pipeline.
            homography_matrix: Optional 9-element list or 3x3 array representing homography.
            fps: Video frames per second.

        Returns:
            Dictionary mapping track_id -> PlayerProfile dict, plus summary statistics.
        """
        # Validate calibration with physical measurement service
        calib_result = physical_measurement_service.validate_calibration(homography_matrix)
        is_calibrated = calib_result.is_valid

        # 1. Group observations by track_id
        track_observations: Dict[int, List[Dict[str, Any]]] = {}

        for frame in frames:
            f_idx = frame.get("frame_idx", 0)
            t_sec = frame.get("timestamp", float(f_idx) / max(1.0, fps))

            for trk in frame.get("tracks", []):
                trk_id = trk.get("track_id")
                if trk_id is None:
                    continue

                if trk_id not in track_observations:
                    track_observations[trk_id] = []

                # Use bottom-center ground contact point
                bottom_center = trk.get("bottom_center")
                if not bottom_center:
                    bbox = trk.get("bbox", [0, 0, 0, 0])
                    bottom_center = [(bbox[0] + bbox[2]) / 2.0, float(bbox[3])]

                u, v = float(bottom_center[0]), float(bottom_center[1])

                track_observations[trk_id].append({
                    "frame_idx": f_idx,
                    "timestamp": round(t_sec, 3),
                    "image_u": round(u, 1),
                    "image_v": round(v, 1),
                    "confidence": trk.get("confidence", 0.0),
                    "team": trk.get("team") or "unknown",
                    "class_name": trk.get("class_name", "player"),
                    "persistent_id": trk.get("persistent_id"),
                })

        # 2. Compute standardized player profiles via physical measurement service
        player_profiles: Dict[str, Any] = {}

        for trk_id, obs_list in track_observations.items():
            if not obs_list:
                continue

            profile = physical_measurement_service.calculate_track_profile(
                trk_id=trk_id,
                observations=obs_list,
                calib_result=calib_result,
                fps=fps,
                gap_threshold_seconds=self.gap_threshold_seconds,
                smoothing_window=self.smoothing_window,
            )
            player_profiles[str(trk_id)] = profile

        return {
            "is_calibrated": is_calibrated,
            "calibration_status": calib_result.status,
            "units": "meters / km/h" if is_calibrated else "pixels / px/s (uncalibrated)",
            "total_players": len(player_profiles),
            "players": player_profiles,
        }

    def compare_players(
        self,
        profiles: Dict[str, Any],
        player_ids: List[int],
    ) -> Dict[str, Any]:
        """Generate side-by-side comparative analytics for selected player IDs."""
        selected_profiles = {}
        for pid in player_ids:
            key = str(pid)
            if key in profiles:
                p = profiles[key]
                selected_profiles[key] = {
                    "track_id": p["track_id"],
                    "persistent_id": p.get("persistent_id"),
                    "team": p["team"],
                    "role": p["role"],
                    "is_calibrated": p.get("is_calibrated", False),
                    "is_reliable": p.get("is_reliable", True),
                    "qualification_status": p.get("qualification_status", "qualified"),
                    "distance_traveled": p["distance_traveled"],
                    "distance_m": p.get("distance_m"),
                    "distance_display": p.get("distance_display", "Not calibrated"),
                    "distance_unit": p.get("distance_unit"),
                    "average_speed": p["average_speed"],
                    "max_speed": p["max_speed"],
                    "average_speed_kmh": p.get("average_speed_kmh"),
                    "max_speed_kmh": p.get("max_speed_kmh"),
                    "speed_unit": p.get("speed_unit"),
                    "duration_seconds": p["duration_seconds"],
                    "continuity": p["continuity"],
                    "movement_intensity": p.get("movement_intensity"),
                    "average_position": p["average_position"],
                    "diagnostic_image_space": p.get("diagnostic_image_space"),
                }

        return {
            "compared_count": len(selected_profiles),
            "players": selected_profiles,
        }
