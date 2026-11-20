"""
Explainable, uncertainty-aware visual possession estimation module.
"""
from typing import Dict, List, Any, Optional, Tuple
import numpy as np

from ..pitch.pitch_model import FootballPitch, default_pitch


class PossessionEstimator:
    """
    Estimates ball possession from ball trajectory and nearest player track positions.
    Applies temporal hysteresis smoothing to prevent jittery single-frame turnover toggles.
    """

    def __init__(
        self,
        proximity_threshold_meters: float = 3.0,
        proximity_threshold_pixels: float = 75.0,
        smoothing_frames: int = 3,
        pitch: Optional[FootballPitch] = None,
    ):
        self.prox_thresh_m = proximity_threshold_meters
        self.prox_thresh_px = proximity_threshold_pixels
        self.smoothing_frames = smoothing_frames
        self.pitch = pitch or default_pitch

    def estimate_possession(
        self,
        frames: List[Dict[str, Any]],
        is_calibrated: bool = False,
        fps: float = 25.0,
    ) -> Dict[str, Any]:
        """
        Calculates frame-by-frame possession state, aggregated percentages, and timeline transitions.
        """
        thresh = self.prox_thresh_m if is_calibrated else self.prox_thresh_px

        raw_states: List[Dict[str, Any]] = []

        for frame in frames:
            f_idx = frame.get("frame_idx", 0)
            t_sec = frame.get("timestamp", float(f_idx) / max(1.0, fps))
            ball = frame.get("ball")

            if not ball or not ball.get("is_detected", False):
                raw_states.append({
                    "frame_idx": f_idx,
                    "timestamp": t_sec,
                    "state": "Ball Unavailable",
                    "team": None,
                    "player_id": None,
                    "distance": None,
                })
                continue

            bx = float(ball.get("x", 0.0))
            by = float(ball.get("y", 0.0))

            # Find distance to closest player from Team A and Team B
            closest_dist_a = 9999.0
            closest_pid_a = None
            closest_dist_b = 9999.0
            closest_pid_b = None

            for trk in frame.get("tracks", []):
                team = trk.get("team")
                if team in ["Referee", "referee"]:
                    continue

                bc = trk.get("bottom_center") or trk.get("center") or [0, 0]
                px, py = float(bc[0]), float(bc[1])
                dist = float(np.hypot(bx - px, by - py))

                if team in ["Team A", "team_a"]:
                    if dist < closest_dist_a:
                        closest_dist_a = dist
                        closest_pid_a = trk.get("track_id")
                elif team in ["Team B", "team_b"]:
                    if dist < closest_dist_b:
                        closest_dist_b = dist
                        closest_pid_b = trk.get("track_id")

            # Determine instantaneous frame state
            a_in_range = closest_dist_a <= thresh
            b_in_range = closest_dist_b <= thresh

            if a_in_range and b_in_range:
                # Contested if distances are very close
                if abs(closest_dist_a - closest_dist_b) < (thresh * 0.35):
                    state = "Contested"
                    controlling_team = None
                    controlling_pid = None
                    dist = min(closest_dist_a, closest_dist_b)
                elif closest_dist_a < closest_dist_b:
                    state = "Team A Possession"
                    controlling_team = "Team A"
                    controlling_pid = closest_pid_a
                    dist = closest_dist_a
                else:
                    state = "Team B Possession"
                    controlling_team = "Team B"
                    controlling_pid = closest_pid_b
                    dist = closest_dist_b
            elif a_in_range:
                state = "Team A Possession"
                controlling_team = "Team A"
                controlling_pid = closest_pid_a
                dist = closest_dist_a
            elif b_in_range:
                state = "Team B Possession"
                controlling_team = "Team B"
                controlling_pid = closest_pid_b
                dist = closest_dist_b
            else:
                state = "Loose Ball"
                controlling_team = None
                controlling_pid = None
                dist = min(closest_dist_a, closest_dist_b)

            raw_states.append({
                "frame_idx": f_idx,
                "timestamp": round(t_sec, 3),
                "state": state,
                "team": controlling_team,
                "player_id": controlling_pid,
                "distance": round(dist, 1) if dist < 9999.0 else None,
            })

        # Apply temporal hysteresis smoothing
        smoothed_states = self._apply_hysteresis_smoothing(raw_states)

        # Build aggregated stats and timeline intervals
        stats, timeline, transitions = self._build_possession_summary(smoothed_states)

        return {
            "disclaimer": "Estimated possession based on visual tracking. Not official match telemetry.",
            "is_calibrated": is_calibrated,
            "proximity_threshold_used": thresh,
            "units": "meters" if is_calibrated else "pixels",
            "percentages": stats,
            "transition_count": transitions,
            "timeline": timeline,
            "sample_states": smoothed_states[::max(1, len(smoothed_states) // 30)],
        }

    def _apply_hysteresis_smoothing(self, raw_states: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Requires 3 consecutive frames of candidate state to switch active possession."""
        if len(raw_states) <= self.smoothing_frames:
            return raw_states

        smoothed = []
        current_state = raw_states[0]["state"]
        current_team = raw_states[0]["team"]
        candidate_count = 0
        candidate_state = current_state

        for s in raw_states:
            st = s["state"]

            if st == current_state:
                candidate_count = 0
                candidate_state = st
            else:
                if st == candidate_state:
                    candidate_count += 1
                    if candidate_count >= self.smoothing_frames:
                        current_state = st
                        current_team = s["team"]
                        candidate_count = 0
                else:
                    candidate_state = st
                    candidate_count = 1

            smoothed.append({
                **s,
                "state": current_state,
                "team": current_team,
            })

        return smoothed

    def _build_possession_summary(
        self,
        states: List[Dict[str, Any]],
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]], int]:
        """Computes duration percentages, transition intervals, and handover count."""
        if not states:
            return {
                "team_a": 0.0,
                "team_b": 0.0,
                "contested": 0.0,
                "loose_or_unavailable": 0.0,
            }, [], 0

        counts = {
            "team_a": 0,
            "team_b": 0,
            "contested": 0,
            "loose_or_unavailable": 0,
        }

        timeline: List[Dict[str, Any]] = []
        transitions = 0
        prev_team = None

        interval_start = states[0]["timestamp"]
        current_state = states[0]["state"]
        current_team = states[0]["team"]

        for i, s in enumerate(states):
            st = s["state"]
            tm = s["team"]

            # Count duration
            if st == "Team A Possession":
                counts["team_a"] += 1
            elif st == "Team B Possession":
                counts["team_b"] += 1
            elif st == "Contested":
                counts["contested"] += 1
            else:
                counts["loose_or_unavailable"] += 1

            # Check transition
            if st != current_state:
                dur = round(s["timestamp"] - interval_start, 2)
                if dur > 0.05:
                    timeline.append({
                        "start_time": round(interval_start, 2),
                        "end_time": round(s["timestamp"], 2),
                        "duration": dur,
                        "state": current_state,
                        "team": current_team,
                    })

                if tm and prev_team and tm != prev_team:
                    transitions += 1
                if tm:
                    prev_team = tm

                interval_start = s["timestamp"]
                current_state = st
                current_team = tm

        # Close final interval
        last_t = states[-1]["timestamp"]
        timeline.append({
            "start_time": round(interval_start, 2),
            "end_time": round(last_t, 2),
            "duration": round(max(0.01, last_t - interval_start), 2),
            "state": current_state,
            "team": current_team,
        })

        # Calculate percentages
        total_frames = len(states)
        percentages = {
            "team_a": round((counts["team_a"] / max(1, total_frames)) * 100.0, 1),
            "team_b": round((counts["team_b"] / max(1, total_frames)) * 100.0, 1),
            "contested": round((counts["contested"] / max(1, total_frames)) * 100.0, 1),
            "loose_or_unavailable": round((counts["loose_or_unavailable"] / max(1, total_frames)) * 100.0, 1),
        }

        return percentages, timeline, transitions
