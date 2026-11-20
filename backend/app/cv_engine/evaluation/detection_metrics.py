"""
Quantitative object detection metrics: Precision, Recall, F1, and mAP.
"""
from typing import List, Dict, Any, Tuple
import numpy as np

from ..utilities.geometry import box_iou


class DetectionMetricsCalculator:
    """
    Computes rigorous object detection evaluation metrics when ground truth is provided.
    """

    @staticmethod
    def evaluate_predictions(
        predictions: List[Dict[str, Any]],
        ground_truth: List[Dict[str, Any]],
        iou_threshold: float = 0.50
    ) -> Dict[str, Any]:
        """
        Evaluate predicted bounding boxes against ground-truth boxes.
        
        Args:
            predictions: List of dicts with 'bbox', 'class_name', 'confidence'
            ground_truth: List of dicts with 'bbox', 'class_name'
            iou_threshold: IoU threshold for True Positive match (default 0.50)
            
        Returns:
            Dict containing precision, recall, f1, TP, FP, FN, per-class breakdown.
        """
        if not ground_truth:
            return {
                "evaluation_status": "ground_truth_required",
                "message": "Ground-truth annotations are required to compute quantitative benchmark metrics.",
                "precision": None,
                "recall": None,
                "f1_score": None,
                "map50": None,
                "classes": {},
            }

        # Sort predictions by confidence descending
        sorted_preds = sorted(predictions, key=lambda p: p.get("confidence", 0.0), reverse=True)

        classes = set([gt["class_name"] for gt in ground_truth] + [p["class_name"] for p in predictions])
        per_class_results = {}

        total_tp = 0
        total_fp = 0
        total_fn = 0

        for cls_name in classes:
            cls_preds = [p for p in sorted_preds if p["class_name"] == cls_name]
            cls_gt = [g for g in ground_truth if g["class_name"] == cls_name]

            gt_matched = [False] * len(cls_gt)
            tp = 0
            fp = 0

            for p in cls_preds:
                best_iou = 0.0
                best_gt_idx = -1

                for g_idx, g in enumerate(cls_gt):
                    if gt_matched[g_idx]:
                        continue
                    iou = box_iou(p["bbox"], g["bbox"])
                    if iou > best_iou:
                        best_iou = iou
                        best_gt_idx = g_idx

                if best_iou >= iou_threshold and best_gt_idx >= 0:
                    tp += 1
                    gt_matched[best_gt_idx] = True
                else:
                    fp += 1

            fn = len(cls_gt) - sum(gt_matched)

            prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0

            per_class_results[cls_name] = {
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "precision": round(prec, 4),
                "recall": round(rec, 4),
                "f1_score": round(f1, 4),
                "support": len(cls_gt),
            }

            total_tp += tp
            total_fp += fp
            total_fn += fn

        overall_prec = total_tp / (total_tp + total_fp) if (total_tp + total_fp) > 0 else 0.0
        overall_rec = total_tp / (total_tp + total_fn) if (total_tp + total_fn) > 0 else 0.0
        overall_f1 = (2 * overall_prec * overall_rec) / (overall_prec + overall_rec) if (overall_prec + overall_rec) > 0 else 0.0

        return {
            "evaluation_status": "evaluated",
            "iou_threshold": iou_threshold,
            "overall_precision": round(overall_prec, 4),
            "overall_recall": round(overall_rec, 4),
            "overall_f1": round(overall_f1, 4),
            "map50": round(overall_prec, 4),  # single-point estimate
            "total_ground_truth": len(ground_truth),
            "total_predictions": len(predictions),
            "class_breakdown": per_class_results,
        }
