"""
Serialization of structured computer vision results to JSON / JSONL.
"""
from pathlib import Path
from typing import Dict, List, Any, Optional
import json

from ..detection.detector_interface import Detection
from ..tracking.tracker_interface import TrackedObject
from ..ball.ball_tracker import BallPoint


class ResultSerializer:
    """
    Serializes frame-by-frame analysis outputs into structured JSON format.
    """

    def __init__(self, output_path: Path):
        self.output_path = Path(output_path)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

    def save_analysis_results(
        self,
        metadata: Dict[str, Any],
        frames_data: List[Dict[str, Any]],
        tracks_summary: Dict[str, Any],
        ball_summary: Dict[str, Any],
    ) -> Path:
        """
        Write complete structured results dictionary to disk as JSON.
        """
        payload = {
            "metadata": metadata,
            "tracks_summary": tracks_summary,
            "ball_summary": ball_summary,
            "frames": frames_data,
        }

        with open(self.output_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

        return self.output_path

    @classmethod
    def load_analysis_results(cls, json_path: Path) -> Optional[Dict[str, Any]]:
        """Load and parse saved results file."""
        if not json_path.exists():
            return None
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f)
