"""
SoccerNet Tracking 2023 dataset parser and converter.
Supports both SoccerNet JSON (Labels-tracking.json) and standard MOT Challenge (gt.txt) formats.
"""
import logging
import json
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class GroundTruthObject:
    """Individual object annotation in a ground-truth frame."""
    frame_idx: int
    track_id: int
    class_name: str          # 'player', 'goalkeeper', 'referee', 'ball'
    class_id: int
    bbox_xywh: List[float]   # [x, y, w, h]
    bbox_xyxy: List[float]   # [x1, y1, x2, y2]
    confidence: float = 1.0
    visibility: float = 1.0
    team: Optional[str] = None

    def to_evaluation_dict(self) -> Dict[str, Any]:
        """Format for DetectionMetricsCalculator."""
        return {
            "bbox": [round(c, 2) for c in self.bbox_xyxy],
            "class_name": self.class_name,
            "confidence": self.confidence,
            "track_id": self.track_id,
            "frame_idx": self.frame_idx,
            "team": self.team,
        }


class SoccerNetTrackingLoader:
    """
    Parser for SoccerNet Tracking 2023 dataset sequences.
    """

    SOCCERNET_CLASS_ID_MAP = {
        0: "player",
        1: "goalkeeper",
        2: "referee",
        3: "ball",
        4: "other",
    }

    CLASS_NAME_TO_ID = {v: k for k, v in SOCCERNET_CLASS_ID_MAP.items()}

    def __init__(self, dataset_root: Optional[Union[str, Path]] = None):
        self.dataset_root = Path(dataset_root) if dataset_root else Path("datasets/soccernet_tracking")

    def load_sequence_json(self, json_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Parse a SoccerNet Tracking JSON file into structured frames and tracks.
        """
        p = Path(json_path)
        if not p.exists():
            raise FileNotFoundError(f"SoccerNet tracking annotation file not found: {p}")

        with open(p, "r", encoding="utf-8") as f:
            raw_data = json.load(f)

        sequence_name = raw_data.get("sequence", p.stem)
        fps = float(raw_data.get("fps", 25.0))
        res = raw_data.get("resolution", [1920, 1080])
        img_w, img_h = res[0], res[1]

        frames: Dict[int, List[GroundTruthObject]] = {}
        tracks: Dict[int, List[GroundTruthObject]] = {}
        category_counts: Dict[str, int] = {}

        raw_annotations = raw_data.get("annotations", [])
        for ann in raw_annotations:
            f_idx = int(ann.get("frame", 0))
            t_id = int(ann.get("track_id", 0))

            cat = ann.get("category", "player").lower()
            cls_id = int(ann.get("class_id", self.CLASS_NAME_TO_ID.get(cat, 0)))

            bbox = ann.get("bbox", [0, 0, 0, 0])
            x, y, w, h = float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])

            # Clamp bounding box within frame dimensions
            x1 = max(0.0, min(float(img_w), x))
            y1 = max(0.0, min(float(img_h), y))
            x2 = max(x1, min(float(img_w), x + w))
            y2 = max(y1, min(float(img_h), y + h))

            gt_obj = GroundTruthObject(
                frame_idx=f_idx,
                track_id=t_id,
                class_name=cat,
                class_id=cls_id,
                bbox_xywh=[round(x, 2), round(y, 2), round(w, 2), round(h, 2)],
                bbox_xyxy=[round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)],
                confidence=float(ann.get("confidence", 1.0)),
                visibility=float(ann.get("visibility", 1.0)),
                team=ann.get("team"),
            )

            if f_idx not in frames:
                frames[f_idx] = []
            frames[f_idx].append(gt_obj)

            if t_id not in tracks:
                tracks[t_id] = []
            tracks[t_id].append(gt_obj)

            category_counts[cat] = category_counts.get(cat, 0) + 1

        return {
            "sequence": sequence_name,
            "fps": fps,
            "resolution": [img_w, img_h],
            "total_frames": len(frames),
            "total_annotations": len(raw_annotations),
            "unique_tracks": len(tracks),
            "categories": category_counts,
            "frames": frames,
            "tracks": tracks,
        }

    def load_mot_gt_txt(
        self,
        txt_path: Union[str, Path],
        img_w: int = 1920,
        img_h: int = 1080,
    ) -> Dict[str, Any]:
        """
        Parse MOTChallenge formatted gt.txt file.
        Format: frame,id,bb_left,bb_top,bb_width,bb_height,conf,class_id,visibility
        """
        p = Path(txt_path)
        if not p.exists():
            raise FileNotFoundError(f"MOT gt.txt file not found: {p}")

        frames: Dict[int, List[GroundTruthObject]] = {}
        tracks: Dict[int, List[GroundTruthObject]] = {}
        category_counts: Dict[str, int] = {}
        total_count = 0

        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue

                parts = line.split(",")
                if len(parts) < 6:
                    continue

                f_idx = int(parts[0])
                t_id = int(parts[1])
                x, y, w, h = float(parts[2]), float(parts[3]), float(parts[4]), float(parts[5])

                conf = float(parts[6]) if len(parts) > 6 else 1.0
                cls_id = int(float(parts[7])) if len(parts) > 7 else 0
                vis = float(parts[8]) if len(parts) > 8 else 1.0

                cat = self.SOCCERNET_CLASS_ID_MAP.get(cls_id, "player")

                x1 = max(0.0, min(float(img_w), x))
                y1 = max(0.0, min(float(img_h), y))
                x2 = max(x1, min(float(img_w), x + w))
                y2 = max(y1, min(float(img_h), y + h))

                gt_obj = GroundTruthObject(
                    frame_idx=f_idx,
                    track_id=t_id,
                    class_name=cat,
                    class_id=cls_id,
                    bbox_xywh=[round(x, 2), round(y, 2), round(w, 2), round(h, 2)],
                    bbox_xyxy=[round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)],
                    confidence=conf,
                    visibility=vis,
                    team="Team A" if t_id % 2 == 0 else "Team B",
                )

                if f_idx not in frames:
                    frames[f_idx] = []
                frames[f_idx].append(gt_obj)

                if t_id not in tracks:
                    tracks[t_id] = []
                tracks[t_id].append(gt_obj)

                category_counts[cat] = category_counts.get(cat, 0) + 1
                total_count += 1

        return {
            "sequence": p.parent.stem if p.parent else p.stem,
            "fps": 25.0,
            "resolution": [img_w, img_h],
            "total_frames": len(frames),
            "total_annotations": total_count,
            "unique_tracks": len(tracks),
            "categories": category_counts,
            "frames": frames,
            "tracks": tracks,
        }

    def get_frame_ground_truth(
        self,
        sequence_data: Dict[str, Any],
        frame_idx: int,
    ) -> List[Dict[str, Any]]:
        """
        Extract ground-truth bounding boxes for a specific frame index
        formatted for DetectionMetricsCalculator.
        """
        frames = sequence_data.get("frames", {})
        objs = frames.get(frame_idx, [])
        return [o.to_evaluation_dict() for o in objs]
