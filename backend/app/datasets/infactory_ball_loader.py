"""
Infactory AI Soccer Ball Tracking dataset parser and validator.
Supports Infactory AI JSON format, YOLO normalized txt format, and CSV tracking formats.
"""
import logging
import json
import csv
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class GroundTruthBallPoint:
    """Single ball observation in ground-truth sequence."""
    frame_idx: int
    is_detected: bool
    bbox_xyxy: Optional[List[float]] = None  # [x1, y1, x2, y2]
    bbox_xywh: Optional[List[float]] = None  # [x, y, w, h]
    center: Optional[Tuple[float, float]] = None
    confidence: float = 1.0
    diameter_pixels: float = 0.0
    visibility_state: str = "clear"  # 'clear', 'motion_blurred', 'occluded', 'out_of_frame'
    motion_blur: bool = False

    def to_evaluation_dict(self) -> Optional[Dict[str, Any]]:
        """Format for DetectionMetricsCalculator."""
        if not self.is_detected or not self.bbox_xyxy:
            return None
        return {
            "bbox": [round(c, 2) for c in self.bbox_xyxy],
            "class_name": "ball",
            "confidence": self.confidence,
            "frame_idx": self.frame_idx,
            "visibility": self.visibility_state,
        }


class InfactoryBallLoader:
    """
    Parser for Infactory AI Soccer Ball Tracking dataset.
    """

    def __init__(self, dataset_root: Optional[Union[str, Path]] = None):
        self.dataset_root = Path(dataset_root) if dataset_root else Path("datasets/infactory_ball")

    def load_json(self, json_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Parse Infactory AI ball tracking JSON file.
        """
        p = Path(json_path)
        if not p.exists():
            raise FileNotFoundError(f"Infactory ball dataset file not found: {p}")

        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)

        dataset_name = data.get("dataset", "Infactory AI Soccer Ball Tracking")
        img_dims = data.get("image_dimensions", [1920, 1080])
        img_w, img_h = img_dims[0], img_dims[1]

        frames: List[GroundTruthBallPoint] = []
        detected_count = 0
        occluded_count = 0
        motion_blurred_count = 0

        for f_data in data.get("frames", []):
            f_idx = int(f_data.get("frame_idx", 0))
            is_det = bool(f_data.get("ball_detected", False))
            vis = f_data.get("visibility", "clear")
            blur = bool(f_data.get("motion_blur", False))
            conf = float(f_data.get("confidence", 1.0 if is_det else 0.0))

            bbox_xywh = None
            bbox_xyxy = None
            center = None
            diameter = 0.0

            if is_det and "bbox" in f_data and f_data["bbox"]:
                bx = f_data["bbox"]
                x, y, w, h = float(bx[0]), float(bx[1]), float(bx[2]), float(bx[3])

                x1 = max(0.0, min(float(img_w), x))
                y1 = max(0.0, min(float(img_h), y))
                x2 = max(x1, min(float(img_w), x + w))
                y2 = max(y1, min(float(img_h), y + h))

                bbox_xywh = [round(x, 2), round(y, 2), round(w, 2), round(h, 2)]
                bbox_xyxy = [round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)]
                center = (round((x1 + x2) / 2.0, 2), round((y1 + y2) / 2.0, 2))
                diameter = round(float((w + h) / 2.0), 1)
                detected_count += 1
            else:
                occluded_count += 1

            if blur:
                motion_blurred_count += 1

            pt = GroundTruthBallPoint(
                frame_idx=f_idx,
                is_detected=is_det,
                bbox_xyxy=bbox_xyxy,
                bbox_xywh=bbox_xywh,
                center=center,
                confidence=conf,
                diameter_pixels=diameter,
                visibility_state=vis,
                motion_blur=blur,
            )
            frames.append(pt)

        return {
            "dataset": dataset_name,
            "license": data.get("license", "CC-BY-4.0"),
            "image_dimensions": [img_w, img_h],
            "total_frames": len(frames),
            "detected_balls_count": detected_count,
            "occluded_balls_count": occluded_count,
            "motion_blurred_count": motion_blurred_count,
            "detection_rate": round(detected_count / max(1, len(frames)), 3),
            "frames": frames,
        }

    def load_yolo_txt(
        self,
        txt_path: Union[str, Path],
        img_w: int = 1920,
        img_h: int = 1080,
        frame_idx: int = 0,
    ) -> Optional[GroundTruthBallPoint]:
        """
        Parse normalized YOLO detection txt file: '<class_id> <x_c> <y_c> <w> <h>'.
        Class 0 is assumed to be ball.
        """
        p = Path(txt_path)
        if not p.exists():
            return None

        with open(p, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip()]

        if not lines:
            return GroundTruthBallPoint(frame_idx=frame_idx, is_detected=False, visibility_state="out_of_frame")

        parts = lines[0].split()
        if len(parts) < 5:
            return None

        cls_id = int(parts[0])
        xc_norm = float(parts[1])
        yc_norm = float(parts[2])
        w_norm = float(parts[3])
        h_norm = float(parts[4])

        xc = xc_norm * img_w
        yc = yc_norm * img_h
        w = w_norm * img_w
        h = h_norm * img_h

        x1 = max(0.0, xc - (w / 2.0))
        y1 = max(0.0, yc - (h / 2.0))
        x2 = min(float(img_w), xc + (w / 2.0))
        y2 = min(float(img_h), yc + (h / 2.0))

        return GroundTruthBallPoint(
            frame_idx=frame_idx,
            is_detected=True,
            bbox_xyxy=[round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)],
            bbox_xywh=[round(x1, 2), round(y1, 2), round(w, 2), round(h, 2)],
            center=(round(xc, 2), round(yc, 2)),
            confidence=1.0,
            diameter_pixels=round((w + h) / 2.0, 1),
            visibility_state="clear",
        )
