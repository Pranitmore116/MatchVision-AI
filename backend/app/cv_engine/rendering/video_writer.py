"""
Video writer for saving annotated video streams with codec fallbacks and browser-compatible H.264 transcoding.
"""
from pathlib import Path
from typing import Tuple, Optional
import subprocess
import shutil
import cv2
import numpy as np

from ..utilities.logging_utils import get_cv_logger

logger = get_cv_logger("video_writer")


def _get_ffmpeg_executable() -> Optional[str]:
    """Locate ffmpeg executable from imageio_ffmpeg or system PATH."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    return shutil.which("ffmpeg")


def transcode_to_web_h264(input_path: Path, output_path: Path) -> bool:
    """
    Transcode an OpenCV-generated MP4 video into a universally browser-playable H.264 / AAC video
    with faststart flags for instant HTML5 streaming without buffering delays.
    """
    ffmpeg_exe = _get_ffmpeg_executable()
    if not ffmpeg_exe:
        logger.warning("FFmpeg executable not available; skipping H.264 web transcode.")
        return False

    temp_out = output_path.parent / f"_temp_web_{output_path.name}"
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i", str(input_path),
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(temp_out),
    ]

    try:
        logger.info(f"Transcoding video to web-compatible H.264: {output_path.name}...")
        res = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=180,
        )
        if res.returncode == 0 and temp_out.exists() and temp_out.stat().st_size > 0:
            if input_path == output_path:
                input_path.unlink(missing_ok=True)
            shutil.move(str(temp_out), str(output_path))
            logger.info(f"H.264 web transcode complete: {output_path.name} ({output_path.stat().st_size / 1024 / 1024:.2f} MB)")
            return True
        else:
            logger.warning(f"FFmpeg transcode failed (exit {res.returncode}): {res.stderr[:200]}")
            if temp_out.exists():
                temp_out.unlink(missing_ok=True)
            return False
    except Exception as e:
        logger.warning(f"FFmpeg transcode error: {e}")
        if temp_out.exists():
            temp_out.unlink(missing_ok=True)
        return False


class AnnotatedVideoWriter:
    """
    Writes processed OpenCV frames to a video file with robust codec fallbacks
    and automatic post-processing to HTML5 browser-compliant H.264.
    """

    def __init__(
        self,
        output_path: Path,
        fps: float = 25.0,
        frame_size: Tuple[int, int] = (1920, 1080),
    ):
        self.output_path = Path(output_path)
        self.fps = max(1.0, float(fps))
        self.frame_size = frame_size  # (width, height)
        self.writer: Optional[cv2.VideoWriter] = None
        self.frames_written = 0
        self._raw_temp_path = self.output_path.parent / f"_raw_{self.output_path.name}"

    def open(self) -> "AnnotatedVideoWriter":
        """Initialize OpenCV VideoWriter with codec fallback."""
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Candidate fourcc codecs (write to intermediate path first)
        candidate_codecs = ["mp4v", "avc1", "H264", "XVID"]
        
        for codec_str in candidate_codecs:
            fourcc = cv2.VideoWriter_fourcc(*codec_str)
            writer = cv2.VideoWriter(
                str(self._raw_temp_path),
                fourcc,
                self.fps,
                self.frame_size,
                isColor=True
            )
            if writer.isOpened():
                self.writer = writer
                logger.info(
                    f"VideoWriter initialized with codec '{codec_str}' at {self.frame_size[0]}x{self.frame_size[1]} @ {self.fps}fps -> {self.output_path.name}"
                )
                return self
            writer.release()

        raise IOError(f"Could not open VideoWriter for {self.output_path} with any candidate codec.")

    def __enter__(self) -> "AnnotatedVideoWriter":
        return self.open()

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.release()

    def write_frame(self, frame: np.ndarray) -> None:
        """Write a single BGR frame."""
        if self.writer is None:
            self.open()

        # Ensure frame dimensions match writer
        h, w = frame.shape[:2]
        if (w, h) != self.frame_size:
            frame = cv2.resize(frame, self.frame_size)

        self.writer.write(frame)
        self.frames_written += 1

    def release(self) -> None:
        """Release VideoWriter, transcode to browser-compatible H.264, and verify generated file."""
        if self.writer is not None:
            self.writer.release()
            self.writer = None

        if self._raw_temp_path.exists() and self._raw_temp_path.stat().st_size > 0:
            # Transcode raw OpenCV output into browser-compatible H.264 MP4
            transcoded = transcode_to_web_h264(self._raw_temp_path, self.output_path)
            if not transcoded:
                # If transcode failed or was skipped, fall back to renaming raw temp to output
                shutil.move(str(self._raw_temp_path), str(self.output_path))
            else:
                self._raw_temp_path.unlink(missing_ok=True)

        if self.output_path.exists():
            size_mb = self.output_path.stat().st_size / (1024 * 1024)
            logger.info(
                f"Closed video writer: {self.output_path.name} ({self.frames_written} frames, {size_mb:.2f} MB)"
            )
        else:
            logger.warning(f"VideoWriter closed but file not found: {self.output_path}")
