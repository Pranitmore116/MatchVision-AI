"""
Geometric computation utilities for bounding boxes and coordinates.
"""
from typing import Tuple, List, Union
import numpy as np


def box_area(box: Union[List[float], Tuple[float, float, float, float]]) -> float:
    """Calculate the area of an [x1, y1, x2, y2] bounding box."""
    w = max(0.0, box[2] - box[0])
    h = max(0.0, box[3] - box[1])
    return w * h


def box_center(box: Union[List[float], Tuple[float, float, float, float]]) -> Tuple[float, float]:
    """Calculate the (cx, cy) center of a bounding box."""
    cx = (box[0] + box[2]) / 2.0
    cy = (box[1] + box[3]) / 2.0
    return (cx, cy)


def box_bottom_center(box: Union[List[float], Tuple[float, float, float, float]]) -> Tuple[float, float]:
    """
    Calculate the (x, y) bottom-center contact point on the pitch ground.
    Crucial for player pitch placement in tactical radar homography.
    """
    cx = (box[0] + box[2]) / 2.0
    by = float(box[3])
    return (cx, by)


def box_iou(box1: Union[List[float], Tuple[float, float, float, float]],
            box2: Union[List[float], Tuple[float, float, float, float]]) -> float:
    """
    Compute Intersection over Union (IoU) between two [x1, y1, x2, y2] boxes.
    """
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])

    intersection_w = max(0.0, x2 - x1)
    intersection_h = max(0.0, y2 - y1)
    intersection_area = intersection_w * intersection_h

    area1 = box_area(box1)
    area2 = box_area(box2)
    union_area = area1 + area2 - intersection_area

    if union_area <= 0.0:
        return 0.0
    return intersection_area / union_area


def batch_box_iou(boxes1: np.ndarray, boxes2: np.ndarray) -> np.ndarray:
    """
    Compute pairwise IoU matrix between N boxes1 and M boxes2.
    boxes1: shape (N, 4) in [x1, y1, x2, y2]
    boxes2: shape (M, 4) in [x1, y1, x2, y2]
    Returns: shape (N, M) IoU matrix
    """
    if len(boxes1) == 0 or len(boxes2) == 0:
        return np.zeros((len(boxes1), len(boxes2)), dtype=np.float32)

    area1 = (boxes1[:, 2] - boxes1[:, 0]) * (boxes1[:, 3] - boxes1[:, 1])
    area2 = (boxes2[:, 2] - boxes2[:, 0]) * (boxes2[:, 3] - boxes2[:, 1])

    lt = np.maximum(boxes1[:, None, :2], boxes2[None, :, :2])  # (N, M, 2)
    rb = np.minimum(boxes1[:, None, 2:], boxes2[None, :, 2:])  # (N, M, 2)

    wh = np.clip(rb - lt, a_min=0, a_max=None)  # (N, M, 2)
    intersection = wh[:, :, 0] * wh[:, :, 1]    # (N, M)

    union = area1[:, None] + area2[None, :] - intersection
    return np.where(union > 0, intersection / union, 0.0)


def clamp_box(box: List[float], max_width: int, max_height: int) -> List[float]:
    """Ensure box coordinates stay strictly within image boundaries."""
    x1 = max(0.0, min(float(box[0]), float(max_width)))
    y1 = max(0.0, min(float(box[1]), float(max_height)))
    x2 = max(x1, min(float(box[2]), float(max_width)))
    y2 = max(y1, min(float(box[3]), float(max_height)))
    return [x1, y1, x2, y2]


def euclidean_distance(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """Compute 2D Euclidean distance between two points."""
    return float(np.sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2))
