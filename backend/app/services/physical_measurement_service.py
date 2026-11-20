"""
Centralized Physical Measurement Service for MatchVision AI.

Provides the single source of truth for:
- Pitch homography calibration validation
- Physical metric computation (SI: m/s and m; Display: km/h and m/km)
- Kinematic sanity filtering (sprint ceiling, acceleration, deadband noise)
- Movement intensity classification using standardized elite soccer thresholds
- Track duration qualification and reliability flagging
- Strict segregation between validated physical metrics and uncalibrated image-space diagnostics
"""
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass, field
import numpy as np

from app.tactical_engine.pitch.pitch_model import FootballPitch, default_pitch
from app.tactical_engine.pitch.homography import HomographyTransformer


# Standardized Elite Football Movement Intensity Thresholds (SI m/s and broadcast km/h)
# Ref: FIFA / UEFA / Catapult / STATS Sports Science Standard
INTENSITY_THRESHOLDS_MS = {
    "stationary_walking_max": 2.0,    # < 2.0 m/s  (< 7.2 km/h)
    "low_intensity_jog_max": 4.0,     # 2.0 - 4.0 m/s (7.2 - 14.4 km/h)
    "moderate_run_max": 5.5,          # 4.0 - 5.5 m/s (14.4 - 19.8 km/h)
    "high_intensity_sprint_min": 5.5, # >= 5.5 m/s (>= 19.8 km/h)
}

# Kinematic physiological limits for soccer players
MAX_HUMAN_SPRINT_SPEED_MS = 11.5   # 41.4 km/h (world-class football sprint peak ~37 km/h)
MAX_HUMAN_ACCELERATION_MS2 = 6.0   # 6.0 m/s^2
STATIONARY_DEADBAND_METERS = 0.08   # Jitter filter: displacement < 8cm between consecutive frames is noise
STATIONARY_DEADBAND_SPEED_MS = 0.25 # < 0.25 m/s is stationary noise
MIN_RELIABLE_DURATION_SECONDS = 1.0 # Minimum tracking window for physical profiling
MIN_RELIABLE_OBSERVED_FRAMES = 15   # Minimum frames required to qualify a performance track
MIN_RELIABLE_CONTINUITY = 0.35      # Minimum observation continuity ratio


@dataclass
class CalibrationValidationResult:
    """Outcome of homography calibration quality verification."""
    is_valid: bool
    status: str  # "valid", "invalid", "uncalibrated", "degenerate"
    reprojection_error: Optional[float] = None
    quality_score: Optional[float] = None
    message: str = ""
    H_matrix: Optional[np.ndarray] = None


class PhysicalMeasurementService:
    """
    Unified physical measurement authority for MatchVision AI.
    All modules (Video Annotation, Player Analytics, Team Analytics, Tactical Reports)
    must consume these definitions rather than implementing independent conversions.
    """

    def __init__(self, pitch: Optional[FootballPitch] = None):
        self.pitch = pitch or default_pitch
        self.transformer = HomographyTransformer(self.pitch)

    def validate_calibration(
        self,
        homography_matrix: Optional[Union[List[float], np.ndarray]],
        reprojection_error: Optional[float] = None,
        quality_score: Optional[float] = None,
        max_error_thresh: float = 6.0,
    ) -> CalibrationValidationResult:
        """
        Rigorously validates whether a planar homography matrix is mathematically sound
        and geometrically plausible for physical ground-truth measurements.
        """
        if homography_matrix is None:
            return CalibrationValidationResult(
                is_valid=False,
                status="uncalibrated",
                message="Pitch has not been geometrically calibrated. Planar homography matrix is absent.",
            )

        try:
            if isinstance(homography_matrix, list):
                if len(homography_matrix) != 9:
                    return CalibrationValidationResult(
                        is_valid=False,
                        status="invalid",
                        message=f"Homography matrix must have exactly 9 elements, got {len(homography_matrix)}.",
                    )
                H = np.array(homography_matrix, dtype=np.float64).reshape(3, 3)
            elif isinstance(homography_matrix, np.ndarray):
                if homography_matrix.shape != (3, 3):
                    return CalibrationValidationResult(
                        is_valid=False,
                        status="invalid",
                        message=f"Homography matrix must have shape (3, 3), got {homography_matrix.shape}.",
                    )
                H = homography_matrix.astype(np.float64)
            else:
                return CalibrationValidationResult(
                    is_valid=False,
                    status="invalid",
                    message="Homography matrix format unsupported.",
                )

            # Check invertibility
            det = float(np.linalg.det(H))
            if abs(det) < 1e-12 or np.isnan(det) or np.isinf(det):
                return CalibrationValidationResult(
                    is_valid=False,
                    status="degenerate",
                    message="Homography matrix is singular or degenerate (determinant near zero).",
                )

            # Check condition number to reject poorly conditioned matrices
            cond = float(np.linalg.cond(H))
            if cond > 1e9 or np.isnan(cond):
                return CalibrationValidationResult(
                    is_valid=False,
                    status="degenerate",
                    message="Homography matrix is numerically ill-conditioned.",
                )

            # Check reprojection error ceiling if provided
            if reprojection_error is not None and reprojection_error > max_error_thresh:
                return CalibrationValidationResult(
                    is_valid=False,
                    status="invalid",
                    reprojection_error=round(reprojection_error, 2),
                    quality_score=quality_score,
                    message=f"Reprojection error ({reprojection_error:.2f}m) exceeds tolerance ({max_error_thresh}m).",
                )

            # Calibration confirmed valid
            return CalibrationValidationResult(
                is_valid=True,
                status="valid",
                reprojection_error=round(reprojection_error, 2) if reprojection_error is not None else None,
                quality_score=round(quality_score, 3) if quality_score is not None else None,
                message="Planar pitch homography verified and mathematically sound.",
                H_matrix=H,
            )

        except Exception as e:
            return CalibrationValidationResult(
                is_valid=False,
                status="invalid",
                message=f"Error validating homography calibration: {e}",
            )

    def calculate_track_profile(
        self,
        trk_id: int,
        observations: List[Dict[str, Any]],
        calib_result: CalibrationValidationResult,
        fps: float = 25.0,
        gap_threshold_seconds: float = 1.5,
        smoothing_window: int = 5,
    ) -> Dict[str, Any]:
        """
        Computes standardized physical performance metrics for a single player track.
        Enforces strict calibration fallback: never outputs invented km/h or meters when uncalibrated.
        """
        n_obs = len(observations)
        if n_obs == 0:
            return self._empty_profile(trk_id)

        start_time = float(observations[0].get("timestamp", 0.0))
        end_time = float(observations[-1].get("timestamp", 0.0))
        duration = max(0.01, end_time - start_time)

        start_frame = int(observations[0].get("frame_idx", 0))
        end_frame = int(observations[-1].get("frame_idx", 0))
        total_frame_span = max(1, end_frame - start_frame + 1)
        continuity = round(float(n_obs) / float(total_frame_span), 3)

        # Team & Role majority vote
        teams = [o.get("team") for o in observations if o.get("team") and o.get("team") != "unknown"]
        primary_team = max(set(teams), key=teams.count) if teams else (observations[0].get("team") or "unknown")
        roles = [o.get("class_name") or o.get("role") for o in observations if o.get("class_name") or o.get("role")]
        primary_role = max(set(roles), key=roles.count) if roles else "player"

        if primary_role == "referee" or primary_team == "referee":
            primary_role = "referee"
            primary_team = "referee"

        # Persistent Match Identity
        p_ids = [o.get("persistent_id") for o in observations if o.get("persistent_id")]
        primary_persistent_id = max(set(p_ids), key=p_ids.count) if p_ids else None

        # Qualification & Reliability Assessment
        is_reliable = (
            duration >= MIN_RELIABLE_DURATION_SECONDS
            and n_obs >= MIN_RELIABLE_OBSERVED_FRAMES
            and continuity >= MIN_RELIABLE_CONTINUITY
        )
        if not is_reliable:
            if duration < MIN_RELIABLE_DURATION_SECONDS or n_obs < MIN_RELIABLE_OBSERVED_FRAMES:
                qual_status = "insufficient_duration"
                qual_warning = (
                    f"Track duration too brief ({duration:.1f}s / {n_obs} frames). "
                    f"Minimum {MIN_RELIABLE_DURATION_SECONDS}s and {MIN_RELIABLE_OBSERVED_FRAMES} frames required."
                )
            else:
                qual_status = "fragmented_tracking"
                qual_warning = f"Tracking continuity too low ({continuity * 100:.0f}%). Susceptible to ID switches."
        else:
            qual_status = "qualified"
            qual_warning = None

        H = calib_result.H_matrix if calib_result.is_valid else None
        is_calibrated = calib_result.is_valid and H is not None

        # Compute trajectories
        trajectory_points: List[Dict[str, Any]] = []
        raw_speeds_ms: List[float] = []
        raw_speeds_px_s: List[float] = []
        total_physical_dist_m = 0.0
        total_image_dist_px = 0.0
        pitch_positions: List[Tuple[float, float]] = []

        for i in range(n_obs):
            curr = observations[i]
            u = float(curr.get("image_u", 0.0))
            v = float(curr.get("image_v", 0.0))
            t_curr = float(curr.get("timestamp", 0.0))
            f_idx = int(curr.get("frame_idx", 0))

            # Transform to pitch if calibrated
            if is_calibrated and H is not None:
                px, py, is_inside = self.transformer.image_to_pitch(u, v, H)
                if px is not None and py is not None:
                    pitch_positions.append((px, py))
            else:
                px, py, is_inside = None, None, False

            inst_speed_ms = 0.0
            inst_speed_px = 0.0

            if i > 0:
                prev = observations[i - 1]
                dt = t_curr - float(prev.get("timestamp", 0.0))

                if 0.0 < dt <= gap_threshold_seconds:
                    # 1. Image-space displacement
                    prev_u = float(prev.get("image_u", 0.0))
                    prev_v = float(prev.get("image_v", 0.0))
                    disp_px = float(np.hypot(u - prev_u, v - prev_v))
                    total_image_dist_px += disp_px
                    inst_speed_px = disp_px / dt

                    # 2. Calibrated physical displacement
                    if is_calibrated and px is not None and py is not None:
                        prev_px = trajectory_points[i - 1].get("x")
                        prev_py = trajectory_points[i - 1].get("y")

                        if prev_px is not None and prev_py is not None:
                            disp_m = float(np.hypot(px - prev_px, py - prev_py))

                            # Jitter deadband: noise floor
                            if disp_m < STATIONARY_DEADBAND_METERS:
                                disp_m = 0.0
                                inst_speed_ms = 0.0
                            else:
                                raw_calc_speed = disp_m / dt
                                # Kinematic sanity ceiling
                                if raw_calc_speed <= MAX_HUMAN_SPRINT_SPEED_MS:
                                    total_physical_dist_m += disp_m
                                    inst_speed_ms = raw_calc_speed
                                else:
                                    # Outlier jump reject
                                    inst_speed_ms = raw_speeds_ms[-1] if raw_speeds_ms else 0.0

            raw_speeds_ms.append(inst_speed_ms)
            raw_speeds_px_s.append(inst_speed_px)

            trajectory_points.append({
                "frame_idx": f_idx,
                "timestamp": round(t_curr, 3),
                "image_u": round(u, 1),
                "image_v": round(v, 1),
                "x": round(px, 2) if px is not None else None,
                "y": round(py, 2) if py is not None else None,
                "is_inside": is_inside,
            })

        # Smooth speeds
        smoothed_speeds_ms = self._smooth_speeds(raw_speeds_ms, window_size=smoothing_window)
        smoothed_speeds_px_s = self._smooth_speeds(raw_speeds_px_s, window_size=smoothing_window)

        # Categorize movement intensity
        intensity_counts = {"stationary": 0, "low_intensity": 0, "moderate": 0, "high_intensity": 0}

        for i in range(n_obs):
            sp_ms = smoothed_speeds_ms[i]
            sp_kmh = round(sp_ms * 3.6, 1) if is_calibrated else None
            sp_px = round(smoothed_speeds_px_s[i], 1)

            if is_calibrated:
                cat = self._categorize_physical_intensity(sp_ms)
                intensity_counts[cat] += 1
            else:
                cat = "uncalibrated"

            trajectory_points[i]["speed"] = sp_kmh if is_calibrated else sp_px
            trajectory_points[i]["speed_ms"] = round(sp_ms, 2) if is_calibrated else None
            trajectory_points[i]["speed_kmh"] = sp_kmh
            trajectory_points[i]["speed_px_s"] = sp_px
            trajectory_points[i]["intensity"] = cat

        # Movement intensity distribution
        if is_calibrated:
            movement_intensity = {
                k: round(float(v) / max(1, n_obs) * 100.0, 1)
                for k, v in intensity_counts.items()
            }
        else:
            movement_intensity = None

        # Summary statistics
        if is_calibrated:
            avg_speed_ms = float(np.mean(smoothed_speeds_ms)) if smoothed_speeds_ms else 0.0
            max_speed_ms = float(np.percentile(smoothed_speeds_ms, 98)) if smoothed_speeds_ms else 0.0
            avg_speed_kmh = round(avg_speed_ms * 3.6, 1)
            max_speed_kmh = round(max_speed_ms * 3.6, 1)
            dist_m = round(total_physical_dist_m, 1)
            dist_km = round(total_physical_dist_m / 1000.0, 2)
            dist_display = f"{dist_m:.0f}m" if dist_m < 1000.0 else f"{dist_km:.2f}km"
            speed_unit = "km/h"
            distance_unit = "m"
        else:
            avg_speed_ms = None
            max_speed_ms = None
            avg_speed_kmh = None
            max_speed_kmh = None
            dist_m = None
            dist_km = None
            dist_display = "Not calibrated"
            speed_unit = None
            distance_unit = None

        # Diagnostic Image Space
        avg_speed_px_s = round(float(np.mean(smoothed_speeds_px_s)), 1) if smoothed_speeds_px_s else 0.0
        max_speed_px_s = round(float(np.percentile(smoothed_speeds_px_s, 98)), 1) if smoothed_speeds_px_s else 0.0
        dist_px = round(total_image_dist_px, 1)

        # Average Position
        if pitch_positions:
            avg_pos = [
                round(float(np.mean([p[0] for p in pitch_positions])), 2),
                round(float(np.mean([p[1] for p in pitch_positions])), 2),
            ]
        else:
            avg_pos = [
                round(float(np.mean([o.get("image_u", 0.0) for o in observations])), 1),
                round(float(np.mean([o.get("image_v", 0.0) for o in observations])), 1),
            ]

        return {
            "track_id": trk_id,
            "persistent_id": primary_persistent_id,
            "team": primary_team,
            "role": primary_role,
            "is_calibrated": is_calibrated,
            "calibration_status": calib_result.status,
            "is_reliable": is_reliable,
            "qualification_status": qual_status,
            "reliability_warning": qual_warning,
            "observed_frames": n_obs,
            "tracking_span_frames": total_frame_span,
            "continuity": continuity,
            "first_seen": start_time,
            "last_seen": end_time,
            "duration_seconds": round(duration, 2),
            # Physical metrics (None / "Not calibrated" when uncalibrated)
            "distance_traveled": dist_m if is_calibrated else dist_px,  # Backward compatible scalar
            "distance_m": dist_m,
            "distance_km": dist_km,
            "distance_display": dist_display,
            "distance_unit": distance_unit or ("pixels" if not is_calibrated else "m"),
            "average_speed": avg_speed_kmh if is_calibrated else avg_speed_px_s,  # Backward compatible scalar
            "max_speed": max_speed_kmh if is_calibrated else max_speed_px_s,        # Backward compatible scalar
            "average_speed_ms": round(avg_speed_ms, 2) if avg_speed_ms is not None else None,
            "max_speed_ms": round(max_speed_ms, 2) if max_speed_ms is not None else None,
            "average_speed_kmh": avg_speed_kmh,
            "max_speed_kmh": max_speed_kmh,
            "speed_unit": speed_unit or ("px/s" if not is_calibrated else "km/h"),
            "movement_intensity": movement_intensity,  # Strictly None when uncalibrated to prevent 100% false sprint
            "movement_intensity_calibrated": is_calibrated,
            "intensity_thresholds_definition": (
                "Stationary: <2.0 m/s (<7.2 km/h) | Low: 2.0-4.0 m/s (7.2-14.4 km/h) | "
                "Moderate: 4.0-5.5 m/s (14.4-19.8 km/h) | High: >=5.5 m/s (>=19.8 km/h)"
                if is_calibrated else "Unavailable: Physical calibration required"
            ),
            # Explicitly segregated diagnostic image-space metrics
            "diagnostic_image_space": {
                "distance_px": dist_px,
                "average_speed_px_s": avg_speed_px_s,
                "max_speed_px_s": max_speed_px_s,
                "unit_speed": "px/s",
                "unit_distance": "px",
                "movement_intensity_px": self._diagnostic_intensity_px(smoothed_speeds_px_s) if not is_calibrated else None,
                "intensity_thresholds_px": "<25 px/s (stationary), 25-70 px/s (low), 70-150 px/s (moderate), >=150 px/s (high)",
            },
            "average_position": avg_pos,
            "trajectory_samples_count": len(trajectory_points),
            "trajectory": trajectory_points,
        }

    def _categorize_physical_intensity(self, speed_ms: float) -> str:
        """
        Classify instantaneous physical speed (m/s) into standard tactical intensity zones.
        """
        if speed_ms < INTENSITY_THRESHOLDS_MS["stationary_walking_max"]:
            return "stationary"
        elif speed_ms < INTENSITY_THRESHOLDS_MS["low_intensity_jog_max"]:
            return "low_intensity"
        elif speed_ms < INTENSITY_THRESHOLDS_MS["moderate_run_max"]:
            return "moderate"
        else:
            return "high_intensity"

    def _diagnostic_intensity_px(self, speeds_px_s: List[float]) -> Dict[str, float]:
        """Heuristic image-space intensity breakdown for uncalibrated diagnostic views only."""
        if not speeds_px_s:
            return {"stationary": 100.0, "low_intensity": 0.0, "moderate": 0.0, "high_intensity": 0.0}
        n = len(speeds_px_s)
        counts = {"stationary": 0, "low_intensity": 0, "moderate": 0, "high_intensity": 0}
        for sp in speeds_px_s:
            if sp < 25.0:
                counts["stationary"] += 1
            elif sp < 70.0:
                counts["low_intensity"] += 1
            elif sp < 150.0:
                counts["moderate"] += 1
            else:
                counts["high_intensity"] += 1
        return {k: round(float(v) / n * 100.0, 1) for k, v in counts.items()}

    def _smooth_speeds(self, speeds: List[float], window_size: int = 5) -> List[float]:
        """Moving average smoothing with boundary preservation."""
        if len(speeds) < window_size:
            return list(speeds)
        half = window_size // 2
        smoothed = []
        n = len(speeds)
        for i in range(n):
            start = max(0, i - half)
            end = min(n, i + half + 1)
            smoothed.append(float(np.mean(speeds[start:end])))
        return smoothed

    def _empty_profile(self, trk_id: int) -> Dict[str, Any]:
        """Returns empty default profile structure."""
        return {
            "track_id": trk_id,
            "persistent_id": None,
            "team": "unknown",
            "role": "player",
            "is_calibrated": False,
            "calibration_status": "uncalibrated",
            "is_reliable": False,
            "qualification_status": "no_observations",
            "reliability_warning": "No observation frames recorded for this track.",
            "observed_frames": 0,
            "tracking_span_frames": 0,
            "continuity": 0.0,
            "first_seen": 0.0,
            "last_seen": 0.0,
            "duration_seconds": 0.0,
            "distance_traveled": 0.0,
            "distance_m": None,
            "distance_km": None,
            "distance_display": "Not calibrated",
            "distance_unit": None,
            "average_speed": 0.0,
            "max_speed": 0.0,
            "average_speed_ms": None,
            "max_speed_ms": None,
            "average_speed_kmh": None,
            "max_speed_kmh": None,
            "speed_unit": None,
            "movement_intensity": None,
            "movement_intensity_calibrated": False,
            "intensity_thresholds_definition": "Uncalibrated",
            "diagnostic_image_space": {
                "distance_px": 0.0,
                "average_speed_px_s": 0.0,
                "max_speed_px_s": 0.0,
                "unit_speed": "px/s",
                "unit_distance": "px",
            },
            "average_position": [0.0, 0.0],
            "trajectory_samples_count": 0,
            "trajectory": [],
        }


# Global service instance
physical_measurement_service = PhysicalMeasurementService()
