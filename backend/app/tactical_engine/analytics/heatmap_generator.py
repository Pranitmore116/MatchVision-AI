"""
Spatial heatmap generation: 2D Gaussian density filtering on calibrated pitch grid.
"""
from typing import Dict, List, Any, Optional, Tuple
import numpy as np
from scipy.ndimage import gaussian_filter

from ..pitch.homography import HomographyTransformer
from ..pitch.pitch_model import FootballPitch, default_pitch


class HeatmapGenerator:
    """
    Computes 2D spatial density distributions for players, teams, and the ball.
    """

    def __init__(
        self,
        pitch: Optional[FootballPitch] = None,
        grid_width: int = 50,    # Longitudinal bins (length)
        grid_height: int = 32,   # Lateral bins (width)
    ):
        self.pitch = pitch or default_pitch
        self.grid_width = grid_width
        self.grid_height = grid_height
        self.transformer = HomographyTransformer(self.pitch)

    def generate_heatmap(
        self,
        frames: List[Dict[str, Any]],
        target_type: str = "team",         # 'team', 'player', 'ball'
        target_id: Optional[str] = "Team A",  # 'Team A', 'Team B', or track_id (e.g. '4')
        homography_matrix: Optional[List[float]] = None,
        sigma: float = 2.5,
        time_range: Optional[Tuple[float, float]] = None,
    ) -> Dict[str, Any]:
        """
        Generates a 2D Gaussian smoothed spatial density matrix.
        """
        is_calibrated = homography_matrix is not None and len(homography_matrix) == 9
        H = np.array(homography_matrix, dtype=np.float64).reshape(3, 3) if is_calibrated else None

        points: List[Tuple[float, float]] = []

        for frame in frames:
            t_sec = frame.get("timestamp", 0.0)
            if time_range and (t_sec < time_range[0] or t_sec > time_range[1]):
                continue

            if target_type == "ball":
                ball = frame.get("ball")
                if ball and ball.get("is_detected"):
                    bx = float(ball.get("x", 0.0))
                    by = float(ball.get("y", 0.0))
                    if is_calibrated and H is not None:
                        X, Y, valid = self.transformer.image_to_pitch(bx, by, H)
                        if valid and X is not None and Y is not None:
                            points.append((X, Y))
                    else:
                        points.append((bx, by))

            else:
                for trk in frame.get("tracks", []):
                    # Filter for player or team
                    if target_type == "player":
                        if str(trk.get("track_id")) != str(target_id):
                            continue
                    elif target_type == "team":
                        trk_team = trk.get("team")
                        if trk_team != target_id and trk_team != f"team_{target_id.lower().replace(' ', '_')}":
                            continue

                    bc = trk.get("bottom_center") or trk.get("center") or [0, 0]
                    u, v = float(bc[0]), float(bc[1])

                    if is_calibrated and H is not None:
                        X, Y, valid = self.transformer.image_to_pitch(u, v, H)
                        if valid and X is not None and Y is not None:
                            points.append((X, Y))
                    else:
                        points.append((u, v))

        if not points:
            # Return empty grid
            return {
                "target_type": target_type,
                "target_id": target_id,
                "is_calibrated": is_calibrated,
                "point_count": 0,
                "grid_width": self.grid_width,
                "grid_height": self.grid_height,
                "sigma": sigma,
                "max_density": 0.0,
                "density_grid": np.zeros((self.grid_height, self.grid_width)).tolist(),
            }

        pts_arr = np.array(points, dtype=np.float64)

        # Determine spatial boundaries
        if is_calibrated:
            x_min, x_max = 0.0, self.pitch.length
            y_min, y_max = 0.0, self.pitch.width
        else:
            x_min, x_max = float(np.min(pts_arr[:, 0])), float(np.max(pts_arr[:, 0]))
            y_min, y_max = float(np.min(pts_arr[:, 1])), float(np.max(pts_arr[:, 1]))
            # Prevent zero range
            if abs(x_max - x_min) < 1.0:
                x_max += 10.0
            if abs(y_max - y_min) < 1.0:
                y_max += 10.0

        # Bin points into 2D histogram
        heatmap_2d, x_edges, y_edges = np.histogram2d(
            pts_arr[:, 0],
            pts_arr[:, 1],
            bins=[self.grid_width, self.grid_height],
            range=[[x_min, x_max], [y_min, y_max]],
        )

        # Transpose so rows are Y (width) and columns are X (length)
        heatmap_2d = heatmap_2d.T

        # Apply 2D Gaussian smoothing
        smoothed = gaussian_filter(heatmap_2d, sigma=sigma, mode="constant", cval=0.0)

        # Normalize to 0.0 - 1.0
        max_val = float(np.max(smoothed))
        if max_val > 0.0:
            smoothed = smoothed / max_val

        return {
            "target_type": target_type,
            "target_id": target_id,
            "is_calibrated": is_calibrated,
            "point_count": len(points),
            "grid_width": self.grid_width,
            "grid_height": self.grid_height,
            "sigma": sigma,
            "max_density": round(max_val, 4),
            "density_grid": np.round(smoothed, 3).tolist(),
        }
