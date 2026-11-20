"""
Team spatial analytics: centroid, width, depth, compactness (convex hull & pairwise), and zone occupation.
"""
from typing import Dict, List, Any, Optional, Tuple
import numpy as np
from scipy.spatial import ConvexHull, distance_matrix

from ..pitch.homography import HomographyTransformer
from ..pitch.pitch_model import FootballPitch, default_pitch
from app.services.physical_measurement_service import physical_measurement_service


class TeamAnalyticsEngine:
    """
    Computes team-level spatial metrics across frames for Team A and Team B.
    """

    def __init__(self, pitch: Optional[FootballPitch] = None):
        self.pitch = pitch or default_pitch
        self.transformer = HomographyTransformer(self.pitch)

    def analyze_teams(
        self,
        frames: List[Dict[str, Any]],
        homography_matrix: Optional[List[float]] = None,
        fps: float = 25.0,
    ) -> Dict[str, Any]:
        """
        Calculates frame-by-frame and aggregated spatial metrics for each team.
        """
        calib_res = physical_measurement_service.validate_calibration(homography_matrix)
        is_calibrated = calib_res.is_valid
        H = calib_res.H_matrix if is_calibrated else None

        team_a_frame_metrics: List[Dict[str, Any]] = []
        team_b_frame_metrics: List[Dict[str, Any]] = []

        all_team_a_points: List[Tuple[float, float]] = []
        all_team_b_points: List[Tuple[float, float]] = []

        for frame in frames:
            f_idx = frame.get("frame_idx", 0)
            t_sec = frame.get("timestamp", float(f_idx) / max(1.0, fps))

            pts_a: List[Tuple[float, float]] = []
            pts_b: List[Tuple[float, float]] = []

            for trk in frame.get("tracks", []):
                team = trk.get("team")
                role = trk.get("class_name") or trk.get("role")
                # Exclude referee from team tactical metrics
                if team in ["Referee", "referee"] or role == "referee":
                    continue

                bottom_center = trk.get("bottom_center")
                if not bottom_center:
                    bbox = trk.get("bbox", [0, 0, 0, 0])
                    bottom_center = [(bbox[0] + bbox[2]) / 2.0, float(bbox[3])]

                u, v = float(bottom_center[0]), float(bottom_center[1])

                if is_calibrated and H is not None:
                    X, Y, is_inside = self.transformer.image_to_pitch(u, v, H)
                    if not is_inside or X is None or Y is None:
                        continue
                else:
                    X, Y = u, v

                if team in ["Team A", "team_a"]:
                    pts_a.append((X, Y))
                    all_team_a_points.append((X, Y))
                elif team in ["Team B", "team_b"]:
                    pts_b.append((X, Y))
                    all_team_b_points.append((X, Y))

            # Compute snapshot metrics for Team A
            if pts_a:
                snapshot_a = self._compute_spatial_snapshot(pts_a, f_idx, t_sec)
                team_a_frame_metrics.append(snapshot_a)

            # Compute snapshot metrics for Team B
            if pts_b:
                snapshot_b = self._compute_spatial_snapshot(pts_b, f_idx, t_sec)
                team_b_frame_metrics.append(snapshot_b)

        # Aggregate metrics across match
        total_match_frames = len(frames)
        team_a_summary = self._summarize_team_metrics(team_a_frame_metrics, all_team_a_points, "Team A", is_calibrated, total_match_frames)
        team_b_summary = self._summarize_team_metrics(team_b_frame_metrics, all_team_b_points, "Team B", is_calibrated, total_match_frames)

        return {
            "is_calibrated": is_calibrated,
            "units": "meters / m^2" if is_calibrated else "pixels / px^2",
            "teams": {
                "team_a": team_a_summary,
                "team_b": team_b_summary,
            },
            "comparison": {
                "team_a_name": "Team A",
                "team_b_name": "Team B",
                "width_ratio": round(
                    team_a_summary["average_width"] / max(0.1, team_b_summary["average_width"]), 2
                ) if team_b_summary["average_width"] > 0 else 1.0,
                "depth_ratio": round(
                    team_a_summary["average_depth"] / max(0.1, team_b_summary["average_depth"]), 2
                ) if team_b_summary["average_depth"] > 0 else 1.0,
                "compactness_ratio": round(
                    team_a_summary["average_compactness"] / max(0.1, team_b_summary["average_compactness"]), 2
                ) if team_b_summary["average_compactness"] > 0 else 1.0,
            },
        }

    def _compute_spatial_snapshot(
        self,
        points: List[Tuple[float, float]],
        frame_idx: int,
        timestamp: float,
    ) -> Dict[str, Any]:
        """Calculates instantaneous centroid, width, depth, and compactness for a set of player points."""
        pts_arr = np.array(points, dtype=np.float64)
        n = len(points)

        centroid_x = float(np.mean(pts_arr[:, 0]))
        centroid_y = float(np.mean(pts_arr[:, 1]))

        # Spread
        xs = pts_arr[:, 0]
        ys = pts_arr[:, 1]
        depth = float(np.max(xs) - np.min(xs)) if n > 1 else 0.0
        width = float(np.max(ys) - np.min(ys)) if n > 1 else 0.0

        # Mean Pairwise Distance
        if n >= 2:
            dists = distance_matrix(pts_arr, pts_arr)
            # Take upper triangle
            triu_indices = np.triu_indices(n, k=1)
            mean_pairwise = float(np.mean(dists[triu_indices]))
        else:
            mean_pairwise = 0.0

        # Convex Hull Area
        hull_area = 0.0
        if n >= 3:
            try:
                hull = ConvexHull(pts_arr)
                hull_area = float(hull.volume)  # In 2D, volume represents area
            except Exception:
                # If points are nearly collinear, hull calculation fails gracefully
                hull_area = 0.0

        return {
            "frame_idx": frame_idx,
            "timestamp": timestamp,
            "player_count": n,
            "centroid": [round(centroid_x, 2), round(centroid_y, 2)],
            "width": round(width, 2),
            "depth": round(depth, 2),
            "compactness_mean_pairwise": round(mean_pairwise, 2),
            "convex_hull_area": round(hull_area, 2),
        }

    def _summarize_team_metrics(
        self,
        frame_metrics: List[Dict[str, Any]],
        all_points: List[Tuple[float, float]],
        team_name: str,
        is_calibrated: bool,
        total_frames: int = 0,
    ) -> Dict[str, Any]:
        """Aggregates frame snapshots into match-wide team spatial intelligence."""
        if not frame_metrics:
            return {
                "team_name": team_name,
                "active_team_frames": 0,
                "player_observations_count": 0,
                "frames_tracked": 0,
                "total_match_frames": total_frames,
                "team_presence_percentage": 0.0,
                "average_centroid": [0.0, 0.0],
                "average_width": 0.0,
                "average_depth": 0.0,
                "average_compactness": 0.0,
                "average_hull_area": 0.0,
                "zone_occupation": {},
                "centroid_trajectory": [],
            }

        avg_cx = float(np.mean([m["centroid"][0] for m in frame_metrics]))
        avg_cy = float(np.mean([m["centroid"][1] for m in frame_metrics]))
        avg_w = float(np.mean([m["width"] for m in frame_metrics]))
        avg_d = float(np.mean([m["depth"] for m in frame_metrics]))
        avg_comp = float(np.mean([m["compactness_mean_pairwise"] for m in frame_metrics]))
        avg_hull = float(np.mean([m["convex_hull_area"] for m in frame_metrics]))

        # Calculate territory & zone occupation distribution
        zone_counts = {
            "defensive_third": 0,
            "middle_third": 0,
            "attacking_third": 0,
            "left_flank": 0,
            "central_channel": 0,
            "right_flank": 0,
        }

        total_pts = len(all_points)
        if total_pts > 0:
            if is_calibrated:
                len_third = self.pitch.length / 3.0
                wid_third = self.pitch.width / 3.0
            else:
                # Heuristic thirds based on bounding envelope of points
                xs = [p[0] for p in all_points]
                ys = [p[1] for p in all_points]
                min_x, max_x = min(xs), max(xs)
                min_y, max_y = min(ys), max(ys)
                len_third = max(1.0, (max_x - min_x) / 3.0)
                wid_third = max(1.0, (max_y - min_y) / 3.0)

            for x, y in all_points:
                # Longitudinal third
                if is_calibrated:
                    if x < len_third:
                        zone_counts["defensive_third"] += 1
                    elif x < 2 * len_third:
                        zone_counts["middle_third"] += 1
                    else:
                        zone_counts["attacking_third"] += 1

                    # Lateral channel
                    if y < wid_third:
                        zone_counts["left_flank"] += 1
                    elif y < 2 * wid_third:
                        zone_counts["central_channel"] += 1
                    else:
                        zone_counts["right_flank"] += 1
                else:
                    # Spatial thirds based on empirical bounding envelope
                    if x < (min_x + len_third):
                        zone_counts["defensive_third"] += 1
                    elif x < (min_x + 2 * len_third):
                        zone_counts["middle_third"] += 1
                    else:
                        zone_counts["attacking_third"] += 1

                    # Lateral channel based on empirical bounding envelope
                    if y < (min_y + wid_third):
                        zone_counts["left_flank"] += 1
                    elif y < (min_y + 2 * wid_third):
                        zone_counts["central_channel"] += 1
                    else:
                        zone_counts["right_flank"] += 1

        zone_percentages = {
            k: round((v / max(1, total_pts)) * 100.0, 1) for k, v in zone_counts.items()
        }

        # Subsample centroid trajectory for frontend display
        step = max(1, len(frame_metrics) // 50)
        centroid_trajectory = [
            {
                "frame_idx": m["frame_idx"],
                "timestamp": round(m["timestamp"], 2),
                "centroid": m["centroid"],
            }
            for m in frame_metrics[::step]
        ]

        active_team_frames = len(frame_metrics)
        player_observations_count = len(all_points)
        presence_pct = round((active_team_frames / max(1, total_frames)) * 100.0, 1) if total_frames > 0 else 0.0

        return {
            "team_name": team_name,
            "active_team_frames": active_team_frames,
            "player_observations_count": player_observations_count,
            "frames_tracked": active_team_frames,
            "total_match_frames": total_frames,
            "team_presence_percentage": presence_pct,
            "average_centroid": [round(avg_cx, 2), round(avg_cy, 2)],
            "average_width": round(avg_w, 2),
            "average_depth": round(avg_d, 2),
            "average_compactness": round(avg_comp, 2),
            "average_hull_area": round(avg_hull, 2),
            "zone_occupation": zone_percentages,
            "centroid_trajectory": centroid_trajectory,
        }
