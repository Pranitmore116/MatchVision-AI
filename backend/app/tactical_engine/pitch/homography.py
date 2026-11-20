"""
Homography estimation, perspective transformation, and calibration validation.
Converts broadcast pixel coordinates into real-world 2D pitch coordinates.
"""
import logging
from typing import List, Tuple, Dict, Any, Optional
import numpy as np
import cv2

from .pitch_model import FootballPitch, default_pitch

logger = logging.getLogger(__name__)


class HomographyTransformer:
    """
    Computes planar homography matrix H and transforms points between broadcast image space and 2D pitch space.
    """

    def __init__(self, pitch: Optional[FootballPitch] = None):
        self.pitch = pitch or default_pitch

    def estimate_homography(
        self,
        image_points: List[Tuple[float, float]],
        pitch_points: List[Tuple[float, float]],
        method: int = cv2.RANSAC,
        ransac_reproj_thresh: float = 5.0,
    ) -> Dict[str, Any]:
        """
        Estimate planar homography matrix H from image pixel points to 2D metric pitch coordinates.

        Args:
            image_points: List of (u, v) pixel coordinates in broadcast image.
            pitch_points: List of (X, Y) corresponding coordinates on the 2D pitch (meters).
            method: OpenCV estimation method (cv2.RANSAC or 0 for standard least-squares).
            ransac_reproj_thresh: Maximum allowed reprojection error in pixels for RANSAC inliers.

        Returns:
            Dictionary containing status, H matrix (3x3), reprojection RMSE, inlier mask, and quality score.
        """
        n_pts = len(image_points)
        if n_pts < 4:
            return {
                "success": False,
                "status": "insufficient_points",
                "message": f"At least 4 correspondences are required to estimate homography (provided: {n_pts}).",
                "homography_matrix": None,
                "reprojection_error": None,
                "quality_score": 0.0,
            }

        src_pts = np.array(image_points, dtype=np.float32).reshape(-1, 1, 2)
        dst_pts = np.array(pitch_points, dtype=np.float32).reshape(-1, 1, 2)

        # Check for non-collinearity
        if not self._check_non_collinear(src_pts.squeeze()) or not self._check_non_collinear(dst_pts.squeeze()):
            return {
                "success": False,
                "status": "collinear_points",
                "message": "Selected correspondence points are collinear; degenerate configuration.",
                "homography_matrix": None,
                "reprojection_error": None,
                "quality_score": 0.0,
            }

        # Estimate H
        try:
            H, mask = cv2.findHomography(src_pts, dst_pts, method, ransac_reproj_thresh)
        except Exception as e:
            logger.error(f"Homography estimation failed: {e}")
            return {
                "success": False,
                "status": "estimation_error",
                "message": str(e),
                "homography_matrix": None,
                "reprojection_error": None,
                "quality_score": 0.0,
            }

        if H is None:
            return {
                "success": False,
                "status": "degenerate_geometry",
                "message": "Homography matrix could not be computed (degenerate geometry).",
                "homography_matrix": None,
                "reprojection_error": None,
                "quality_score": 0.0,
            }

        # Determinant and invertibility check
        det = np.linalg.det(H)
        if abs(det) < 1e-9:
            return {
                "success": False,
                "status": "singular_matrix",
                "message": "Estimated homography matrix is singular or non-invertible.",
                "homography_matrix": None,
                "reprojection_error": None,
                "quality_score": 0.0,
            }

        # Compute Root Mean Square Reprojection Error (RMSE) in image space
        rmse, inlier_ratio = self.compute_reprojection_error(H, image_points, pitch_points, mask)

        # Quality scoring
        quality_score = self._compute_quality_score(n_pts, rmse, inlier_ratio)
        status_label = "calibrated" if quality_score >= 0.50 else "degraded"

        return {
            "success": True,
            "status": status_label,
            "message": f"Homography estimated with RMSE={rmse:.2f}px ({n_pts} points, inlier ratio {inlier_ratio:.0%}).",
            "homography_matrix": H.flatten().tolist(),  # 9-element list
            "homography_matrix_2d": H.tolist(),
            "reprojection_error": round(float(rmse), 3),
            "inlier_ratio": round(float(inlier_ratio), 3),
            "quality_score": round(float(quality_score), 3),
            "num_correspondences": n_pts,
        }

    def image_to_pitch(
        self,
        u: float,
        v: float,
        H: np.ndarray,
    ) -> Tuple[Optional[float], Optional[float], bool]:
        """
        Projects single broadcast image point (u, v) into 2D metric pitch coordinates (X, Y).

        Returns:
            (X, Y, is_inside_pitch): Coordinates in meters and flag indicating pitch boundary containment.
        """
        if H is None:
            return None, None, False

        H_mat = np.array(H, dtype=np.float64).reshape(3, 3)
        pt = np.array([u, v, 1.0], dtype=np.float64)

        projected = H_mat @ pt
        w = projected[2]

        if abs(w) < 1e-9:
            return None, None, False

        X = float(projected[0] / w)
        Y = float(projected[1] / w)

        is_inside = self.pitch.is_inside_pitch(X, Y, margin=5.0)
        return round(X, 2), round(Y, 2), is_inside

    def batch_image_to_pitch(
        self,
        points: List[Tuple[float, float]],
        H: np.ndarray,
    ) -> List[Dict[str, Any]]:
        """
        Batch transformation for multiple player bottom-center points.
        """
        if H is None or len(points) == 0:
            return []

        H_mat = np.array(H, dtype=np.float64).reshape(3, 3)
        pts_arr = np.array([[p[0], p[1], 1.0] for p in points], dtype=np.float64).T  # 3 x N

        projected = H_mat @ pts_arr  # 3 x N
        w = projected[2, :]

        results = []
        for i in range(len(points)):
            scale = w[i]
            if abs(scale) < 1e-9:
                results.append({"x": None, "y": None, "is_valid": False, "zone": "Invalid"})
                continue

            X = float(projected[0, i] / scale)
            Y = float(projected[1, i] / scale)
            is_valid = self.pitch.is_inside_pitch(X, Y, margin=6.0)
            zone = self.pitch.get_pitch_zone(X, Y) if is_valid else "Out of Pitch"

            results.append({
                "x": round(X, 2),
                "y": round(Y, 2),
                "is_valid": is_valid,
                "zone": zone,
            })

        return results

    def pitch_to_image(
        self,
        X: float,
        Y: float,
        H: np.ndarray,
    ) -> Tuple[Optional[float], Optional[float]]:
        """
        Reverse projection from pitch coordinates (X, Y) back to broadcast pixel coordinates (u, v).
        Uses inverse homography H^-1.
        """
        if H is None:
            return None, None

        H_mat = np.array(H, dtype=np.float64).reshape(3, 3)
        try:
            H_inv = np.linalg.inv(H_mat)
        except np.linalg.LinAlgError:
            return None, None

        pt = np.array([X, Y, 1.0], dtype=np.float64)
        projected = H_inv @ pt
        w = projected[2]

        if abs(w) < 1e-9:
            return None, None

        u = float(projected[0] / w)
        v = float(projected[1] / w)
        return round(u, 2), round(v, 2)

    def compute_reprojection_error(
        self,
        H: np.ndarray,
        image_points: List[Tuple[float, float]],
        pitch_points: List[Tuple[float, float]],
        mask: Optional[np.ndarray] = None,
    ) -> Tuple[float, float]:
        """
        Calculates Root-Mean-Square Error (RMSE) in image space by projecting pitch points back to image.
        """
        try:
            H_inv = np.linalg.inv(H)
        except np.linalg.LinAlgError:
            return 999.0, 0.0

        errors = []
        n = len(image_points)
        inlier_count = 0

        for i in range(n):
            X, Y = pitch_points[i]
            u_true, v_true = image_points[i]

            u_proj, v_proj = self.pitch_to_image(X, Y, H)
            if u_proj is None or v_proj is None:
                continue

            dist = np.hypot(u_true - u_proj, v_true - v_proj)
            errors.append(dist ** 2)

            if dist < 8.0:
                inlier_count += 1

        if not errors:
            return 999.0, 0.0

        rmse = float(np.sqrt(np.mean(errors)))
        inlier_ratio = float(inlier_count / n) if n > 0 else 0.0
        return rmse, inlier_ratio

    def _check_non_collinear(self, pts: np.ndarray) -> bool:
        """Verify that at least 3 points do not lie on the same straight line."""
        if len(pts) < 3:
            return False
        # Calculate rank of points matrix with homogeneous coordinate
        homog = np.hstack([pts, np.ones((len(pts), 1))])
        rank = np.linalg.matrix_rank(homog)
        return rank >= 3

    def _compute_quality_score(self, n_pts: int, rmse: float, inlier_ratio: float) -> float:
        """
        Combines point count, reprojection error, and inlier ratio into a normalized 0.0 to 1.0 confidence score.
        """
        # Point count factor: 4 is 0.5, 6 is 0.8, 8+ is 1.0
        pts_factor = min(1.0, 0.5 + (max(0, n_pts - 4) * 0.125))

        # Error factor: rmse < 3px is 1.0, rmse > 20px is 0.0
        error_factor = max(0.0, min(1.0, 1.0 - (rmse / 20.0)))

        # Combined weighted score
        score = (pts_factor * 0.35) + (error_factor * 0.40) + (inlier_ratio * 0.25)
        return float(np.clip(score, 0.0, 1.0))
