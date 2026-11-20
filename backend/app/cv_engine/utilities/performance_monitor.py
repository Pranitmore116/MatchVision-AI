"""
Performance and FPS monitoring utilities for the CV pipeline.
"""
import time
from typing import Dict, Any, Optional


class PerformanceMonitor:
    """Tracks latency, frame-rates, and resource utilization during processing."""

    def __init__(self, total_frames: int = 0):
        self.total_frames = total_frames
        self.processed_frames = 0
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        self.frame_times = []
        self._last_frame_timestamp = None

    def start(self) -> None:
        """Mark start of pipeline processing."""
        self.start_time = time.perf_counter()
        self._last_frame_timestamp = self.start_time

    def tick_frame(self) -> float:
        """
        Record completion of a single processed frame.
        Returns the duration taken for this frame in milliseconds.
        """
        now = time.perf_counter()
        delta = now - (self._last_frame_timestamp or now)
        self._last_frame_timestamp = now
        self.processed_frames += 1

        # Keep a rolling window of the last 100 frame times
        self.frame_times.append(delta)
        if len(self.frame_times) > 100:
            self.frame_times.pop(0)

        return delta * 1000.0  # ms

    def finish(self) -> None:
        """Mark end of processing."""
        self.end_time = time.perf_counter()

    @property
    def elapsed_seconds(self) -> float:
        """Total elapsed processing time."""
        if not self.start_time:
            return 0.0
        end = self.end_time or time.perf_counter()
        return max(0.001, end - self.start_time)

    @property
    def current_fps(self) -> float:
        """Rolling average FPS over recent frames."""
        if not self.frame_times:
            return 0.0
        avg_delta = sum(self.frame_times) / len(self.frame_times)
        return 1.0 / avg_delta if avg_delta > 0 else 0.0

    @property
    def overall_fps(self) -> float:
        """Overall average FPS across all processed frames."""
        if self.processed_frames == 0 or self.elapsed_seconds == 0:
            return 0.0
        return self.processed_frames / self.elapsed_seconds

    @property
    def progress_percentage(self) -> float:
        """Percentage of total frames processed (0.0 to 100.0)."""
        if self.total_frames <= 0:
            return 100.0 if self.processed_frames > 0 else 0.0
        pct = (self.processed_frames / self.total_frames) * 100.0
        return min(100.0, max(0.0, pct))

    def get_summary(self) -> Dict[str, Any]:
        """Return structured performance summary dictionary."""
        return {
            "total_frames": self.total_frames,
            "processed_frames": self.processed_frames,
            "elapsed_seconds": round(self.elapsed_seconds, 2),
            "average_fps": round(self.overall_fps, 2),
            "progress_percent": round(self.progress_percentage, 1),
            "avg_latency_ms": round((1000.0 / self.overall_fps) if self.overall_fps > 0 else 0.0, 2),
        }
