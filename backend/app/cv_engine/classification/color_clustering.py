"""
Color clustering for automatic team separation (Team A vs Team B) and referee/goalkeeper identification.
"""
from typing import List, Tuple, Dict, Optional
import cv2
import numpy as np


class TeamColorClusterer:
    """
    Partitions player jersey color samples into two distinct team clusters
    and detects referees and goalkeepers as kit outliers and distinctive color uniforms.
    Uses K-Means clustering with cluster separation diagnostics.
    """

    def __init__(self, min_cluster_distance: float = 25.0):
        self.min_cluster_distance = min_cluster_distance
        self.team_a_center: Optional[np.ndarray] = None
        self.team_b_center: Optional[np.ndarray] = None
        self.cluster_distance: float = 0.0
        self.is_fitted = False

    def fit(self, color_samples: List[np.ndarray]) -> bool:
        """
        Fit 2-cluster model on player RGB color vectors.
        
        Returns:
            True if 2 distinct teams were reliably resolved, False if ambiguous.
        """
        if len(color_samples) < 4:
            return False

        X = np.array(color_samples, dtype=np.float32)

        try:
            # Use scikit-learn KMeans if installed, otherwise robust numpy K-Means
            from sklearn.cluster import KMeans
            kmeans = KMeans(n_clusters=2, n_init=10, random_state=42)
            kmeans.fit(X)
            centers = kmeans.cluster_centers_
        except ImportError:
            # Fallback pure NumPy 2-means
            centers = self._numpy_kmeans(X, k=2)

        dist = float(np.linalg.norm(centers[0] - centers[1]))

        if dist < self.min_cluster_distance:
            # Team jerseys are too similar in color under current lighting
            self.is_fitted = False
            return False

        self.team_a_center = centers[0]
        self.team_b_center = centers[1]
        self.cluster_distance = dist
        self.is_fitted = True
        return True

    def is_referee_color(self, rgb_color: np.ndarray) -> Tuple[bool, float]:
        """
        Check if an RGB color matches standard soccer referee kits:
        1. Neon Yellow / Volt / Bright Lime
        2. Neon Orange / Amber
        3. Pure Black / Dark Charcoal
        4. Bright Turquoise / Cyan
        5. Neon Pink
        """
        rgb_uint8 = np.clip(rgb_color, 0, 255).astype(np.uint8)
        rgb_1px = np.uint8([[rgb_uint8]])
        hsv_1px = cv2.cvtColor(rgb_1px, cv2.COLOR_RGB2HSV)[0, 0]
        h, s, v = int(hsv_1px[0]), int(hsv_1px[1]), int(hsv_1px[2])

        # 1. Neon Yellow / Lime (OpenCV Hue: 20-45, high saturation and value)
        if 20 <= h <= 48 and s >= 55 and v >= 120:
            return True, 0.92

        # 2. Neon Orange / Amber (OpenCV Hue: 6-19, high saturation and value)
        if 6 <= h <= 19 and s >= 100 and v >= 135:
            return True, 0.90

        # 3. All-Black / Charcoal (Classic FIFA Referee: very low value/brightness)
        if v < 55 and s < 110:
            return True, 0.88

        # 4. Bright Turquoise / Cyan (OpenCV Hue: 82-102, high sat and val)
        if 82 <= h <= 102 and s >= 75 and v >= 130:
            return True, 0.85

        # 5. Neon Pink / Magenta (OpenCV Hue: 150-175, high sat and val)
        if 150 <= h <= 175 and s >= 90 and v >= 125:
            return True, 0.88

        return False, 0.0

    def predict_role_and_team(
        self,
        color: np.ndarray,
        bbox: Optional[List[float]] = None,
        frame_w: Optional[int] = None,
        frame_h: Optional[int] = None,
        pitch_pos: Optional[Tuple[float, float]] = None,
    ) -> Tuple[str, str, float]:
        """
        Comprehensive role and team classification.
        Returns:
            (role, team, confidence)
            where role in ('player', 'referee', 'goalkeeper', 'unknown')
            and team in ('team_a', 'team_b', 'referee', 'unknown')
        """
        if not self.is_fitted or self.team_a_center is None or self.team_b_center is None:
            # Check referee color standalone even before full clustering warmup
            is_ref, ref_conf = self.is_referee_color(color)
            if is_ref:
                return "referee", "referee", ref_conf
            return "unknown", "unknown", 0.0

        dist_a = float(np.linalg.norm(color - self.team_a_center))
        dist_b = float(np.linalg.norm(color - self.team_b_center))
        total_dist = dist_a + dist_b + 1e-6
        min_dist = min(dist_a, dist_b)

        # 1. Referee Detection: Check referee signature and cluster outlier status
        is_ref_kit, ref_score = self.is_referee_color(color)
        sep = max(35.0, self.cluster_distance)

        # If it matches referee kit signature AND is significantly distant from the closer team cluster
        if is_ref_kit and (min_dist > 0.35 * sep or abs(dist_a - dist_b) / total_dist < 0.20):
            return "referee", "referee", max(0.85, ref_score)

        # Distinct color outlier from both teams (e.g. min_dist > 0.45 * cluster separation)
        if min_dist > max(35.0, 0.45 * sep):
            # Check if positioned in goal mouth area -> Goalkeeper
            is_near_goal = False
            if pitch_pos is not None:
                px, py = pitch_pos
                if px < 20.0 or px > 85.0:  # Within 20m of either goal line
                    is_near_goal = True
            elif bbox and frame_w and frame_h:
                bx = (bbox[0] + bbox[2]) / 2.0
                if bx < frame_w * 0.20 or bx > frame_w * 0.80:
                    is_near_goal = True

            if is_near_goal and not is_ref_kit:
                # Associate GK to closest team half or label goalkeeper
                gk_team = "team_a" if dist_a <= dist_b else "team_b"
                return "goalkeeper", gk_team, 0.85

            if is_ref_kit:
                return "referee", "referee", 0.88

            # Genuine unclassified outlier
            return "unknown", "unknown", 0.40

        # 2. Outfield Player Team Assignment
        rel_diff = abs(dist_a - dist_b) / total_dist

        if dist_a < dist_b:
            confidence = 1.0 - (dist_a / total_dist)
            if rel_diff < 0.10 or confidence < 0.54:
                return "player", "unknown", confidence
            return "player", "team_a", confidence
        else:
            confidence = 1.0 - (dist_b / total_dist)
            if rel_diff < 0.10 or confidence < 0.54:
                return "player", "unknown", confidence
            return "player", "team_b", confidence

    def predict(self, color: np.ndarray) -> Tuple[str, float]:
        """
        Backward-compatible prediction returning (team_label, confidence_score).
        """
        role, team, conf = self.predict_role_and_team(color)
        if role == "referee":
            return "referee", conf
        return team, conf

    def _numpy_kmeans(self, X: np.ndarray, k: int = 2, max_iter: int = 20) -> np.ndarray:
        """Fallback lightweight K-Means using NumPy."""
        # Initialize centers with min and max points
        centers = np.array([X.min(axis=0), X.max(axis=0)], dtype=np.float32)
        for _ in range(max_iter):
            # Compute distances to centers
            dists = np.linalg.norm(X[:, None, :] - centers[None, :, :], axis=2)
            labels = np.argmin(dists, axis=1)
            new_centers = np.zeros_like(centers)
            for j in range(k):
                pts = X[labels == j]
                new_centers[j] = pts.mean(axis=0) if len(pts) > 0 else centers[j]
            if np.allclose(centers, new_centers, atol=1.0):
                break
            centers = new_centers
        return centers
