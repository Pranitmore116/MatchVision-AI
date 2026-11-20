"""
SoccerNet Camera Calibration 2023 dataset parser and validator.
Extracts 2D pitch keypoints, lines, and camera homography matrices.
"""
import logging
import json
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union
import numpy as np

from ..tactical_engine.pitch.pitch_model import default_pitch, FootballPitch
from ..tactical_engine.pitch.homography import HomographyTransformer

logger = logging.getLogger(__name__)


class SoccerNetCalibrationLoader:
    """
    Parser for SoccerNet Camera Calibration 2023 challenge datasets.
    """

    def __init__(self, pitch: Optional[FootballPitch] = None):
        self.pitch = pitch or default_pitch
        self.transformer = HomographyTransformer(self.pitch)

    def load_calibration_json(self, json_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Parse SoccerNet calibration JSON.
        """
        p = Path(json_path)
        if not p.exists():
            raise FileNotFoundError(f"Calibration file not found: {p}")

        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)

        image_name = data.get("image", p.stem)
        resolution = data.get("resolution", [1920, 1080])

        raw_keypoints = data.get("keypoints", [])
        correspondences = []
        valid_keypoints = 0

        for kp in raw_keypoints:
            img_pt = kp.get("image_point")
            pitch_pt = kp.get("pitch_point")
            name = kp.get("name", "landmark")

            if not img_pt or not pitch_pt:
                continue

            u, v = float(img_pt[0]), float(img_pt[1])
            x, y = float(pitch_pt[0]), float(pitch_pt[1])

            # Verify inside pitch dimensions
            is_valid = self.pitch.is_inside_pitch(x, y, margin=2.0)

            correspondences.append({
                "name": name,
                "image_point": [round(u, 2), round(v, 2)],
                "pitch_point": [round(x, 2), round(y, 2)],
                "is_valid_pitch_coord": is_valid,
            })
            if is_valid:
                valid_keypoints += 1

        # Camera Homography matrix
        camera_data = data.get("camera", {})
        h_matrix = camera_data.get("homography_matrix_3x3") or camera_data.get("homography")
        flat_h = None
        reprojection_error = None

        if h_matrix:
            h_arr = np.array(h_matrix, dtype=np.float64).reshape(3, 3)
            flat_h = h_arr.flatten().tolist()

            # Compute reprojection RMSE using keypoints
            if len(correspondences) >= 4:
                img_pts = [tuple(c["image_point"]) for c in correspondences]
                pitch_pts = [tuple(c["pitch_point"]) for c in correspondences]
                reprojection_error, inlier_ratio = self.transformer.compute_reprojection_error(
                    h_arr, img_pts, pitch_pts
                )

        return {
            "image": image_name,
            "resolution": resolution,
            "total_keypoints": len(correspondences),
            "valid_pitch_keypoints": valid_keypoints,
            "correspondences": correspondences,
            "lines": data.get("lines", []),
            "homography_matrix": flat_h,
            "reprojection_error": round(float(reprojection_error), 2) if reprojection_error is not None else None,
            "pitch_dimensions": {
                "length": self.pitch.length,
                "width": self.pitch.width,
            },
        }

    def convert_to_calibration_payload(self, calibration_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert parsed SoccerNet calibration into format ready for
        POST /api/analysis/{id}/calibration.
        """
        corrs = [
            {
                "image_point": c["image_point"],
                "pitch_point": c["pitch_point"],
                "landmark_id": c["name"],
            }
            for c in calibration_data.get("correspondences", [])
            if c.get("is_valid_pitch_coord", True)
        ]

        dims = calibration_data.get("pitch_dimensions", {})
        return {
            "correspondences": corrs,
            "pitch_length": dims.get("length", 105.0),
            "pitch_width": dims.get("width", 68.0),
        }
