"""
Dataset validation subsystem: audits annotation integrity, bounding box geometry, and class mapping consistency.
"""
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union

logger = logging.getLogger(__name__)


class DatasetValidator:
    """
    Validates dataset structure, annotation geometry, and class semantics.
    """

    SUPPORTED_CLASSES = {"player", "goalkeeper", "referee", "ball", "other"}

    @classmethod
    def validate_tracking_data(
        cls,
        sequence_data: Dict[str, Any],
        max_img_w: int = 1920,
        max_img_h: int = 1080,
    ) -> Dict[str, Any]:
        """
        Validate parsed tracking sequence annotations.
        """
        frames = sequence_data.get("frames", {})
        total_boxes = 0
        degenerate_boxes = 0
        out_of_bounds = 0
        invalid_classes = 0

        for f_idx, objs in frames.items():
            for obj in objs:
                total_boxes += 1
                bx = obj.bbox_xywh
                w, h = bx[2], bx[3]
                x1, y1, x2, y2 = obj.bbox_xyxy

                # Degenerate size
                if w <= 0 or h <= 0:
                    degenerate_boxes += 1

                # Out of bounds
                if x1 < 0 or y1 < 0 or x2 > max_img_w + 10 or y2 > max_img_h + 10:
                    out_of_bounds += 1

                # Class validation
                if obj.class_name not in cls.SUPPORTED_CLASSES:
                    invalid_classes += 1

        is_valid = (degenerate_boxes == 0) and (invalid_classes == 0)

        return {
            "is_valid": is_valid,
            "total_boxes_audited": total_boxes,
            "degenerate_boxes": degenerate_boxes,
            "out_of_bounds_boxes": out_of_bounds,
            "invalid_classes_count": invalid_classes,
            "frames_count": len(frames),
            "unique_tracks_count": sequence_data.get("unique_tracks", 0),
            "status": "VALID" if is_valid else "CORRUPTED",
        }

    @classmethod
    def validate_calibration_data(
        cls,
        calibration_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Validate pitch keypoint coordinates and homography matrices.
        """
        corrs = calibration_data.get("correspondences", [])
        total_kps = len(corrs)
        valid_kps = sum(1 for c in corrs if c.get("is_valid_pitch_coord", True))

        has_homography = calibration_data.get("homography_matrix") is not None
        reproj_error = calibration_data.get("reprojection_error")

        # Must have at least 4 valid keypoints for homography
        is_sufficient = valid_kps >= 4

        return {
            "is_valid": is_sufficient,
            "total_keypoints": total_kps,
            "valid_pitch_keypoints": valid_kps,
            "has_camera_homography": has_homography,
            "reprojection_error_px": reproj_error,
            "status": "READY_FOR_CALIBRATION" if is_sufficient else "INSUFFICIENT_LANDMARKS",
        }

    @classmethod
    def validate_ball_data(
        cls,
        ball_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Validate ball tracking coordinates, sizes, and detection rates.
        """
        frames = ball_data.get("frames", [])
        total_frames = len(frames)
        detected = ball_data.get("detected_balls_count", 0)

        implausible_sizes = 0
        for f in frames:
            if f.is_detected:
                # Standard broadcast soccer ball is between 5px and 60px
                if f.diameter_pixels < 4 or f.diameter_pixels > 80:
                    implausible_sizes += 1

        det_rate = ball_data.get("detection_rate", 0.0)
        is_valid = (implausible_sizes == 0) and (det_rate > 0.0)

        return {
            "is_valid": is_valid,
            "total_frames": total_frames,
            "detected_balls": detected,
            "detection_rate": det_rate,
            "implausible_ball_sizes": implausible_sizes,
            "status": "VALID" if is_valid else "WARNING",
        }
