"""
Annotation format converters: translates between SoccerNet, COCO, YOLO, and MOTChallenge standards.
"""
import logging
import json
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union

logger = logging.getLogger(__name__)


class AnnotationConverter:
    """
    Translates annotations between SoccerNet, COCO, YOLO, and MOTChallenge formats.
    """

    @staticmethod
    def soccernet_to_coco(
        sequence_data: Dict[str, Any],
        output_json_path: Optional[Union[str, Path]] = None,
    ) -> Dict[str, Any]:
        """
        Convert a SoccerNet Tracking sequence into standard MS-COCO Object Detection JSON format.
        """
        res = sequence_data.get("resolution", [1920, 1080])
        img_w, img_h = res[0], res[1]

        categories = [
            {"id": 0, "name": "player", "supercategory": "person"},
            {"id": 1, "name": "goalkeeper", "supercategory": "person"},
            {"id": 2, "name": "referee", "supercategory": "person"},
            {"id": 3, "name": "ball", "supercategory": "sports"},
        ]

        images = []
        annotations = []
        ann_id = 1

        for f_idx, objs in sequence_data.get("frames", {}).items():
            images.append({
                "id": f_idx,
                "file_name": f"frame_{f_idx:06d}.jpg",
                "width": img_w,
                "height": img_h,
            })

            for obj in objs:
                bx = obj.bbox_xywh
                x, y, w, h = bx[0], bx[1], bx[2], bx[3]
                annotations.append({
                    "id": ann_id,
                    "image_id": f_idx,
                    "category_id": obj.class_id,
                    "bbox": [x, y, w, h],
                    "area": round(w * h, 2),
                    "iscrowd": 0,
                    "track_id": obj.track_id,
                })
                ann_id += 1

        coco_payload = {
            "info": {
                "description": f"MatchVision AI converted from {sequence_data.get('sequence', 'SoccerNet')}",
                "version": "1.0",
                "year": 2026,
            },
            "licenses": [{"id": 1, "name": "SoccerNet Research Use"}],
            "categories": categories,
            "images": images,
            "annotations": annotations,
        }

        if output_json_path:
            out_p = Path(output_json_path)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            with open(out_p, "w", encoding="utf-8") as f:
                json.dump(coco_payload, f, indent=2)

        return coco_payload

    @staticmethod
    def soccernet_to_yolo_txt_lines(
        objects: List[Any],
        img_w: int = 1920,
        img_h: int = 1080,
    ) -> List[str]:
        """
        Convert list of GroundTruthObject into YOLO normalized format text lines:
        <class_id> <x_center_norm> <y_center_norm> <width_norm> <height_norm>
        """
        lines = []
        for obj in objects:
            bx = obj.bbox_xywh
            x, y, w, h = bx[0], bx[1], bx[2], bx[3]

            xc = (x + (w / 2.0)) / float(img_w)
            yc = (y + (h / 2.0)) / float(img_h)
            wn = w / float(img_w)
            hn = h / float(img_h)

            line = f"{obj.class_id} {xc:.6f} {yc:.6f} {wn:.6f} {hn:.6f}"
            lines.append(line)

        return lines

    @staticmethod
    def pipeline_predictions_to_mot_format(
        frames_predictions: List[Dict[str, Any]],
    ) -> List[str]:
        """
        Convert MatchVision AI CV pipeline output into MOT challenge format lines:
        frame,id,left,top,width,height,conf,-1,-1,-1
        """
        lines = []
        for frame in frames_predictions:
            f_idx = frame.get("frame_idx", 0) + 1  # MOT Challenge is 1-indexed

            for trk in frame.get("tracks", []):
                t_id = trk.get("track_id", 0)
                bbox = trk.get("bbox", [0, 0, 0, 0])
                x1, y1, x2, y2 = bbox[0], bbox[1], bbox[2], bbox[3]
                w = max(0.0, x2 - x1)
                h = max(0.0, y2 - y1)
                conf = trk.get("confidence", 1.0)

                line = f"{f_idx},{t_id},{x1:.1f},{y1:.1f},{w:.1f},{h:.1f},{conf:.2f},-1,-1,-1"
                lines.append(line)

        return lines
