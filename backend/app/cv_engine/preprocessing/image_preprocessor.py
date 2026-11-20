"""
Image preprocessing and letterbox utilities for model inference.
"""
from typing import Tuple, List, Optional
import cv2
import numpy as np


class ImagePreprocessor:
    """Handles image enhancement, letterbox resizing, and coordinate unscaling."""

    def __init__(self, target_size: int = 640):
        self.target_size = target_size

    def letterbox(
        self,
        im: np.ndarray,
        new_shape: Tuple[int, int] = (640, 640),
        color: Tuple[int, int, int] = (114, 114, 114),
        auto: bool = True,
        scaleup: bool = True,
        stride: int = 32
    ) -> Tuple[np.ndarray, float, Tuple[float, float]]:
        """
        Resize and pad image while meeting stride-multiple constraints.
        
        Returns:
            (letterboxed_image, scale_ratio, (pad_w, pad_h))
        """
        shape = im.shape[:2]  # current shape [height, width]
        if isinstance(new_shape, int):
            new_shape = (new_shape, new_shape)

        # Scale ratio (new / old)
        r = min(new_shape[0] / shape[0], new_shape[1] / shape[1])
        if not scaleup:  # only scale down, do not scale up
            r = min(r, 1.0)

        # Compute padding
        new_unpad = (int(round(shape[1] * r)), int(round(shape[0] * r)))
        dw = new_shape[1] - new_unpad[0]  # width padding
        dh = new_shape[0] - new_unpad[1]  # height padding

        if auto:  # minimum rectangle
            dw = float(np.mod(dw, stride))
            dh = float(np.mod(dh, stride))

        dw /= 2.0  # divide padding into 2 sides
        dh /= 2.0

        if shape[::-1] != new_unpad:  # resize
            im = cv2.resize(im, new_unpad, interpolation=cv2.INTER_LINEAR)

        top = int(round(dh - 0.1))
        bottom = int(round(dh + 0.1))
        left = int(round(dw - 0.1))
        right = int(round(dw + 0.1))

        im = cv2.copyMakeBorder(
            im, top, bottom, left, right, cv2.BORDER_CONSTANT, value=color
        )
        return im, r, (dw, dh)

    def scale_coords(
        self,
        img1_shape: Tuple[int, int],
        coords: List[float],
        img0_shape: Tuple[int, int],
        ratio_pad: Optional[Tuple[float, Tuple[float, float]]] = None
    ) -> List[float]:
        """
        Rescale [x1, y1, x2, y2] from letterboxed img1_shape back to original img0_shape.
        """
        if ratio_pad is None:  # calculate from shapes
            gain = min(img1_shape[0] / img0_shape[0], img1_shape[1] / img0_shape[1])
            pad = (
                (img1_shape[1] - img0_shape[1] * gain) / 2.0,
                (img1_shape[0] - img0_shape[0] * gain) / 2.0,
            )
        else:
            gain = ratio_pad[0]
            pad = ratio_pad[1]

        x1 = (coords[0] - pad[0]) / gain
        y1 = (coords[1] - pad[1]) / gain
        x2 = (coords[2] - pad[0]) / gain
        y2 = (coords[3] - pad[1]) / gain

        # Clip to original image boundaries
        x1 = max(0.0, min(x1, float(img0_shape[1])))
        y1 = max(0.0, min(y1, float(img0_shape[0])))
        x2 = max(0.0, min(x2, float(img0_shape[1])))
        y2 = max(0.0, min(y2, float(img0_shape[0])))
        return [round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)]

    def apply_clahe(self, img: np.ndarray, clip_limit: float = 2.0) -> np.ndarray:
        """
        Apply Contrast Limited Adaptive Histogram Equalization on the Luminance channel.
        Useful for floodlit stadium matches with harsh shadows.
        """
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(8, 8))
        l_clahe = clahe.apply(l)
        enhanced_lab = cv2.merge((l_clahe, a, b))
        return cv2.cvtColor(enhanced_lab, cv2.COLOR_LAB2BGR)
