"""
Video reader for OpenCV frame extraction and stream navigation.
"""
from pathlib import Path
from typing import Generator, Tuple, Optional, Dict, Any, Union
import cv2
import numpy as np

from .utilities.logging_utils import get_cv_logger

logger = get_cv_logger("video_reader")


class VideoReader:
    """
    Stream-oriented video frame extractor using OpenCV VideoCapture.
    Guarantees proper resource release and safe streaming without loading
    the full video into memory.
    """

    def __init__(self, video_path: Union[str, Path]):
        self.video_path = Path(video_path)
        self.cap: Optional[cv2.VideoCapture] = None
        self._fps: float = 0.0
        self._frame_count: int = 0
        self._width: int = 0
        self._height: int = 0
        self._duration: float = 0.0
        self._is_opened: bool = False

    def open(self) -> "VideoReader":
        """Open the video capture stream and validate headers."""
        if not self.video_path.exists():
            raise FileNotFoundError(f"Video file does not exist: {self.video_path}")

        self.cap = cv2.VideoCapture(str(self.video_path))
        if not self.cap.isOpened():
            raise IOError(f"OpenCV could not open video stream: {self.video_path}")

        self._fps = float(self.cap.get(cv2.CAP_PROP_FPS) or 25.0)
        self._frame_count = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        self._width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        self._height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        
        if self._fps > 0 and self._frame_count > 0:
            self._duration = self._frame_count / self._fps
        else:
            self._duration = 0.0

        self._is_opened = True
        logger.info(
            f"Opened video: {self.video_path.name} "
            f"({self._width}x{self._height} @ {self._fps:.1f}fps, {self._frame_count} frames, {self._duration:.1f}s)"
        )
        return self

    def __enter__(self) -> "VideoReader":
        return self.open()

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def close(self) -> None:
        """Release OpenCV video capture resources."""
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self._is_opened = False

    @property
    def fps(self) -> float:
        return self._fps

    @property
    def frame_count(self) -> int:
        return self._frame_count

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    @property
    def duration(self) -> float:
        return self._duration

    def get_metadata(self) -> Dict[str, Any]:
        """Return video properties dictionary."""
        return {
            "filename": self.video_path.name,
            "width": self._width,
            "height": self._height,
            "fps": round(self._fps, 2) if self._fps is not None else 0.0,
            "frame_count": self._frame_count,
            "duration_seconds": round(self._duration, 2) if self._duration is not None else 0.0,
        }

    def read_frames(
        self,
        sample_rate: int = 1,
        max_frames: Optional[int] = None
    ) -> Generator[Tuple[int, float, np.ndarray], None, None]:
        """
        Stream frames from the video.
        
        Yields:
            (frame_idx, timestamp_seconds, frame_bgr)
            
        Args:
            sample_rate: Process every N-th frame (default 1 = all frames).
            max_frames: Optional cap on total frames read.
        """
        if not self._is_opened or self.cap is None:
            self.open()

        current_idx = 0
        yielded_count = 0

        while self.cap.isOpened():
            if current_idx % sample_rate == 0:
                ret, frame = self.cap.read()
                if not ret or frame is None:
                    break

                timestamp = current_idx / self._fps if self._fps > 0 else 0.0
                yield (current_idx, timestamp, frame)
                yielded_count += 1

                if max_frames is not None and yielded_count >= max_frames:
                    break
            else:
                # Fast forward without decoding unneeded frame pixels
                if not self.cap.grab():
                    break

            current_idx += 1

    def seek_frame(self, frame_idx: int) -> Optional[np.ndarray]:
        """Seek and read a specific frame by index."""
        if not self._is_opened or self.cap is None:
            self.open()
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = self.cap.read()
        return frame if ret else None
