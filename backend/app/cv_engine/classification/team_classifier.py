"""
Team classifier coordinator with temporal voting smoothing.
"""
from typing import List, Dict, Optional
from collections import defaultdict
import numpy as np

from .jersey_feature_extractor import JerseyFeatureExtractor
from .color_clustering import TeamColorClusterer
from ..tracking.tracker_interface import TrackedObject
from ..utilities.logging_utils import get_cv_logger

logger = get_cv_logger("team_classifier")


class TeamClassifier:
    """
    Manages jersey color sampling, cluster fitting, and temporal voting
    to achieve stable Team A vs Team B assignments.
    """

    def __init__(self, warmup_frames: int = 15):
        self.extractor = JerseyFeatureExtractor()
        self.clusterer = TeamColorClusterer()
        self.warmup_frames = warmup_frames

        # Collected color samples during warmup: List of RGB np.ndarray
        self._warmup_samples: List[np.ndarray] = []
        
        # Track-specific voting history: track_id -> List of predicted team strings
        self._vote_history: Dict[int, List[str]] = defaultdict(list)
        
        # Stable cached assignment: track_id -> team_name, track_id -> role
        self.assigned_teams: Dict[int, str] = {}
        self.assigned_roles: Dict[int, str] = {}
        self.is_ready = False

    def reset(self) -> None:
        """Reset internal history and cluster state."""
        self._warmup_samples.clear()
        self._vote_history.clear()
        self.assigned_teams.clear()
        self.assigned_roles.clear()
        self.is_ready = False

    def process_frame_tracks(
        self,
        frame: np.ndarray,
        tracks: List[TrackedObject],
        frame_idx: int
    ) -> None:
        """
        Extract jersey features for active tracks and update role and team assignments.
        """
        fh, fw = frame.shape[:2]

        # Step 1: Collect features for warmup if not yet fitted
        if not self.clusterer.is_fitted:
            for t in tracks:
                crop = self.extractor.extract_jersey_crop(frame, t.bbox)
                color = self.extractor.get_dominant_jersey_color(crop)
                if color is not None:
                    # Filter out obvious referee kits from outfield team clustering
                    is_ref, _ = self.clusterer.is_referee_color(color)
                    if not is_ref:
                        self._warmup_samples.append(color)

            # Attempt fitting when sufficient samples are gathered
            if len(self._warmup_samples) >= 8 or frame_idx >= self.warmup_frames:
                success = self.clusterer.fit(self._warmup_samples)
                if success:
                    logger.info(
                        f"Team color clustering established successfully with {len(self._warmup_samples)} samples."
                    )
                    self.is_ready = True
                else:
                    logger.info("Jersey colors too similar or insufficient separation; will retry.")

        # Step 2: Classify individual tracks
        for t in tracks:
            # Handle tracks explicitly tagged by detector model (e.g. SoccerNet model)
            if t.class_name == "referee":
                t.team = "referee"
                self.assigned_teams[t.track_id] = "referee"
                self.assigned_roles[t.track_id] = "referee"
                continue

            if t.class_name == "goalkeeper":
                self.assigned_roles[t.track_id] = "goalkeeper"
                # Keep team if known, otherwise determine
                if t.track_id in self.assigned_teams:
                    t.team = self.assigned_teams[t.track_id]
                continue

            # Performance optimization: if already stably classified, apply cached values
            if t.track_id in self.assigned_teams:
                t.team = self.assigned_teams[t.track_id]
                if t.track_id in self.assigned_roles:
                    t.class_name = self.assigned_roles[t.track_id]
                continue

            crop = self.extractor.extract_jersey_crop(frame, t.bbox)
            color = self.extractor.get_dominant_jersey_color(crop)

            if color is not None:
                role, team, conf = self.clusterer.predict_role_and_team(
                    color=color,
                    bbox=t.bbox,
                    frame_w=fw,
                    frame_h=fh,
                )

                if role == "referee":
                    self._vote_history[t.track_id].append("referee")
                    if len(self._vote_history[t.track_id]) >= 2:
                        self.assigned_teams[t.track_id] = "referee"
                        self.assigned_roles[t.track_id] = "referee"
                    t.class_name = "referee"
                    t.team = "referee"

                elif role == "goalkeeper":
                    self.assigned_roles[t.track_id] = "goalkeeper"
                    t.class_name = "goalkeeper"
                    t.team = team
                    if team != "unknown":
                        self.assigned_teams[t.track_id] = team

                elif team in ("team_a", "team_b"):
                    self._vote_history[t.track_id].append(team)
                    if len(self._vote_history[t.track_id]) > 10:
                        self._vote_history[t.track_id].pop(0)

                    votes = self._vote_history[t.track_id]
                    team_a_votes = votes.count("team_a")
                    team_b_votes = votes.count("team_b")
                    stable_team = "team_a" if team_a_votes >= team_b_votes else "team_b"

                    if len(votes) >= 2:
                        self.assigned_teams[t.track_id] = stable_team
                        self.assigned_roles[t.track_id] = "player"

                    t.team = stable_team
                    t.class_name = "player"
                else:
                    t.team = self.assigned_teams.get(t.track_id, "unknown")
                    t.class_name = self.assigned_roles.get(t.track_id, "unknown")
            else:
                t.team = self.assigned_teams.get(t.track_id, "unknown")
                t.class_name = self.assigned_roles.get(t.track_id, "unknown")
