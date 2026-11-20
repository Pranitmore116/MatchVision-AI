"""
Frame sampling strategy manager for processing speed optimization.
"""
from typing import Dict, Any


class FrameSampler:
    """Manages frame sampling rates based on user mode or target speed."""

    MODE_MAP = {
        "standard": 1,  # Every frame (full tracking resolution)
        "fast": 2,      # Every 2nd frame (2x speedup)
        "detailed": 1,  # Every frame with high resolution
        "preview": 5,   # Every 5th frame (fast preview)
    }

    @classmethod
    def get_sample_rate(cls, mode: str, requested_rate: int = 1) -> int:
        """Resolve the effective sampling rate."""
        if requested_rate and requested_rate > 1:
            return requested_rate
        return cls.MODE_MAP.get(mode.lower(), 1)
