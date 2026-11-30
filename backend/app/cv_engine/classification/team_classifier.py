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

        # Track-specific voting histories: track_id -> List of predicted team/role strings
        self._vote_history: Dict[int, List[str]] = defaultdict(list)
        self._role_history: Dict[int, List[str]] = defaultdict(list)

        # Stable cached assignment: track_id -> team_name, track_id -> role
        self.assigned_teams: Dict[int, str] = {}
        self.assigned_roles: Dict[int, str] = {}
        self.is_ready = False

    def reset(self) -> None:
        """Reset internal history and cluster state."""
        self._warmup_samples.clear()
        self._vote_history.clear()
        self._role_history.clear()
        self.assigned_teams.clear()
        self.assigned_roles.clear()
        self.is_ready = False

    def process_frame_tracks(
        self,
        frame: np.ndarray,
        tracks: List[TrackedObject],
        frame_idx: int,
        pitch_positions: Optional[Dict[int, tuple]] = None,
    ) -> None:
        """
        Extract jersey features for active tracks and update role and team assignments
        using multi-frame majority voting (eliminates 1-frame referee/goalkeeper noise).
        """
        fh, fw = frame.shape[:2]
        pitch_positions = pitch_positions or {}

        # Step 1: Collect features for warmup until at least 16 clean samples are gathered
        if not self.clusterer.is_fitted:
            for t in tracks:
                crop = self.extractor.extract_jersey_crop(frame, t.bbox)
                color = self.extractor.get_dominant_jersey_color(crop)
                if color is not None:
                    is_ref, _ = self.clusterer.is_referee_color(color)
                    if not is_ref:
                        self._warmup_samples.append(color)

            if len(self._warmup_samples) >= 16 or (frame_idx >= self.warmup_frames and len(self._warmup_samples) >= 6):
                success = self.clusterer.fit(self._warmup_samples)
                if success:
                    logger.info(
                        f"Team color clustering established successfully with {len(self._warmup_samples)} samples."
                    )
                    self.is_ready = True
                else:
                    logger.info("Jersey colors too similar or insufficient separation; will retry.")

        # Step 2: Classify individual tracks with strict temporal voting
        for t in tracks:
            # Handle tracks explicitly tagged by fine-tuned detector model (e.g. SoccerNet model)
            if t.class_name == "referee":
                t.team = "referee"
                self.assigned_teams[t.track_id] = "referee"
                self.assigned_roles[t.track_id] = "referee"
                continue

            if t.class_name == "goalkeeper":
                self.assigned_roles[t.track_id] = "goalkeeper"
                if t.track_id in self.assigned_teams:
                    t.team = self.assigned_teams[t.track_id]
                elif not t.team:
                    t.team = "goalkeeper"
                continue

            # Performance optimization: apply cached values once stably locked
            if t.track_id in self.assigned_teams and t.track_id in self.assigned_roles:
                t.team = self.assigned_teams[t.track_id]
                t.class_name = self.assigned_roles[t.track_id]
                continue

            crop = self.extractor.extract_jersey_crop(frame, t.bbox)
            color = self.extractor.get_dominant_jersey_color(crop)

            if color is not None:
                role, team, _conf = self.clusterer.predict_role_and_team(
                    color=color,
                    bbox=t.bbox,
                    frame_w=fw,
                    frame_h=fh,
                    pitch_pos=pitch_positions.get(t.track_id),
                )

                r_hist = self._role_history[t.track_id]
                r_hist.append(role)
                if len(r_hist) > 12:
                    r_hist.pop(0)

                if team in ("team_a", "team_b"):
                    t_hist = self._vote_history[t.track_id]
                    t_hist.append(team)
                    if len(t_hist) > 12:
                        t_hist.pop(0)

                ref_votes = r_hist.count("referee")
                gk_votes = r_hist.count("goalkeeper")
                player_votes = r_hist.count("player")

                # Referee requires >= 5 consistent frames and >= 70% majority to prevent shadow false-positives
                if ref_votes >= 5 and (ref_votes / len(r_hist)) >= 0.70:
                    self.assigned_teams[t.track_id] = "referee"
                    self.assigned_roles[t.track_id] = "referee"
                    t.class_name = "referee"
                    t.team = "referee"
                # Goalkeeper requires >= 5 consistent frames in goal box with distinct jersey
                elif gk_votes >= 5 and (gk_votes / len(r_hist)) >= 0.70:
                    t_hist = self._vote_history[t.track_id]
                    gk_team = team if team in ("team_a", "team_b") else (
                        "team_a" if t_hist.count("team_a") >= t_hist.count("team_b") else "team_b"
                    )
                    self.assigned_roles[t.track_id] = "goalkeeper"
                    if gk_team in ("team_a", "team_b"):
                        self.assigned_teams[t.track_id] = gk_team
                    t.class_name = "goalkeeper"
                    t.team = gk_team
                elif player_votes >= 2 and self._vote_history[t.track_id]:
                    t_hist = self._vote_history[t.track_id]
                    stable_team = "team_a" if t_hist.count("team_a") >= t_hist.count("team_b") else "team_b"
                    if len(t_hist) >= 3:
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
