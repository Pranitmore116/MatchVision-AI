"""
YOLO Object Detector implementation for MatchVision AI.
"""
from pathlib import Path
from typing import List, Dict, Any, Optional, Union
import numpy as np

from .detector_interface import BaseDetector, Detection
from .class_mapping import SoccerClassMapper
from ..config import cv_settings
from ..utilities.geometry import clamp_box, box_area
from ..utilities.logging_utils import get_cv_logger

logger = get_cv_logger("yolo_detector")


class YOLOSoccerDetector(BaseDetector):
    """
    Ultralytics YOLO wrapper specialized for soccer match detection.
    Supports standard COCO checkpoints (YOLOv8n/s/m/x) and fine-tuned SoccerNet models.
    """

    def __init__(
        self,
        model_name_or_path: Optional[Union[str, Path]] = None,
        conf_threshold: float = 0.40,
        iou_threshold: float = 0.45,
        img_size: int = 640,
        device: Optional[str] = None
    ):
        self.model_name = str(model_name_or_path or cv_settings.DEFAULT_MODEL_NAME)
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.img_size = img_size
        self.device = device or cv_settings.device
        
        self.model = None
        self._is_loaded = False
        
        # Check if model is a soccernet or coco model
        is_soccernet = "soccernet" in self.model_name.lower() or "soccer" in self.model_name.lower()
        self.class_mapper = SoccerClassMapper(model_type="soccernet" if is_soccernet else "coco")

    def is_available(self) -> bool:
        """Check if model can be initialized or downloaded."""
        try:
            from ultralytics import YOLO
            return True
        except ImportError:
            return False

    def load_model(self) -> bool:
        """Load YOLO model weights into memory."""
        if self._is_loaded and self.model is not None:
            return True

        try:
            from ultralytics import YOLO
            
            # Resolve model path
            local_path = cv_settings.MODELS_DIR / self.model_name
            target = str(local_path) if local_path.exists() else self.model_name
            
            logger.info(f"Loading YOLO model '{target}' on device '{self.device}'...")
            self.model = YOLO(target)
            
            # Transfer to specified device (cpu or cuda:0)
            if hasattr(self.model, "to"):
                self.model.to(self.device)
                
            self._is_loaded = True
            logger.info(f"YOLO model successfully loaded on {self.device}.")
            return True
        except Exception as e:
            logger.warning(f"Could not load YOLO model '{self.model_name}': {e}")
            self._is_loaded = False
            return False

    def detect(
        self,
        frame: np.ndarray,
        frame_idx: int = 0,
        timestamp: float = 0.0,
        conf_threshold: Optional[float] = None
    ) -> List[Detection]:
        """
        Run inference on frame and return soccer detections.
        """
        conf_thresh = conf_threshold if conf_threshold is not None else self.conf_threshold
        detections: List[Detection] = []

        if not self._is_loaded or self.model is None:
            # Attempt to lazy load
            if not self.load_model():
                # If model is unavailable, return empty list without crashing
                return []

        h, w = frame.shape[:2]

        try:
            # Run Ultralytics inference with soccer-specific class filtering for maximum throughput
            predict_kwargs = {
                "source": frame,
                "conf": conf_thresh,
                "iou": self.iou_threshold,
                "imgsz": self.img_size,
                "device": self.device,
                "verbose": False,
            }
            if self.class_mapper.model_type == "coco":
                predict_kwargs["classes"] = [0, 32]

            results = self.model.predict(**predict_kwargs)

            if not results or len(results) == 0:
                return []

            res = results[0]
            boxes = res.boxes

            if boxes is None or len(boxes) == 0:
                return []

            # Extract coordinates, scores, classes
            coords = boxes.xyxy.cpu().numpy()
            scores = boxes.conf.cpu().numpy()
            classes = boxes.cls.cpu().numpy().astype(int)

            for i in range(len(coords)):
                raw_cls_id = int(classes[i])
                confidence = float(scores[i])
                box = coords[i].tolist()

                # Map class to soccer domain
                mapped_name = self.class_mapper.map_class(raw_cls_id)
                if not mapped_name:
                    continue  # Ignore non-soccer classes (e.g. cars, benches)

                # Clamp box to frame boundaries
                clamped = clamp_box(box, max_width=w, max_height=h)

                # Validate bounding box area:
                # Soccer balls can be as small as 4x4 (16 px^2).
                # Distant outfield players in wide tactical shots can be 4x10 (40 px^2).
                min_area = 16.0 if mapped_name == "ball" else 36.0
                if box_area(clamped) < min_area:
                    continue

                detections.append(
                    Detection(
                        frame_idx=frame_idx,
                        timestamp=timestamp,
                        bbox=clamped,
                        confidence=confidence,
                        class_id=raw_cls_id,
                        class_name=mapped_name,
                        model_id=self.model_name,
                    )
                )

        except Exception as e:
            logger.error(f"Inference error on frame {frame_idx}: {e}")

        return detections

    def get_info(self) -> Dict[str, Any]:
        """Return detector metadata."""
        return {
            "model_name": self.model_name,
            "device": self.device,
            "loaded": self._is_loaded,
            "conf_threshold": self.conf_threshold,
            "iou_threshold": self.iou_threshold,
            "classes_supported": list(set(self.class_mapper.mapping.values())),
        }
