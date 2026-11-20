"""
Two-Layer Player Tracking and Persistent Identity (Re-ID) Engine.
Maintains Layer A (temporary ByteTrack IDs) and Layer B (persistent match identities).
"""
from typing import List, Dict, Any, Optional, Tuple, Set
from dataclasses import dataclass, field
import numpy as np

from .tracker_interface import TrackedObject
from ..utilities.logging_utils import get_cv_logger

logger = get_cv_logger("player_reid")


@dataclass
class PersistentPlayer:
    """Represents a unique real-world match participant across the match."""
    persistent_id: str             # e.g. 'P01', 'P02', 'R01', 'U01'
    team: str                      # 'team_a', 'team_b', 'referee', 'goalkeeper', 'unknown'
    role: str = "player"           # 'player', 'referee', 'goalkeeper', 'unknown'
    associated_track_ids: Set[int] = field(default_factory=set)
    last_frame_idx: int = 0
    last_timestamp: float = 0.0
    last_position: Tuple[float, float] = (0.0, 0.0)      # (bottom_x, bottom_y)
    last_velocity: Tuple[float, float] = (0.0, 0.0)      # (vx, vy)
    color_feature: Optional[np.ndarray] = None           # HSV/RGB mean feature vector
    confidence: float = 1.0
    confidence_level: str = "high"                       # 'high', 'medium', 'low'
    total_frames_active: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "persistent_id": self.persistent_id,
            "team": self.team,
            "role": self.role,
            "associated_track_ids": sorted(list(self.associated_track_ids)),
            "last_frame_idx": self.last_frame_idx,
            "last_timestamp": round(self.last_timestamp, 3) if self.last_timestamp is not None else 0.0,
            "last_position": [round(c, 1) if c is not None else 0.0 for c in self.last_position],
            "confidence": round(self.confidence, 3) if self.confidence is not None else 1.0,
            "confidence_level": self.confidence_level,
            "total_frames_active": self.total_frames_active,
        }


class PersistentReIDManager:
    """
    Associates fragmented ByteTrack temporary IDs to persistent match identities
    using jersey color features, team constraints, spatial velocity, and temporal continuity.
    Strictly separates football players (P01...) from referees (R01...) and unknown entities (U01...).
    """

    def __init__(
        self,
        max_time_gap_seconds: float = 45.0,
        high_conf_thresh: float = 0.75,
        med_conf_thresh: float = 0.58,
    ):
        self.max_time_gap_seconds = max_time_gap_seconds
        self.high_conf_thresh = high_conf_thresh
        self.med_conf_thresh = med_conf_thresh

        self.players: Dict[str, PersistentPlayer] = {}         # persistent_id -> PersistentPlayer
        self.track_to_persistent: Dict[int, str] = {}           # track_id -> persistent_id
        self._next_player_counter: int = 1
        self._next_ref_counter: int = 1
        self._next_unknown_counter: int = 1

    def reset(self) -> None:
        """Clear all persistent identities and state."""
        self.players.clear()
        self.track_to_persistent.clear()
        self._next_player_counter = 1
        self._next_ref_counter = 1
        self._next_unknown_counter = 1

    def update_frame_identities(
        self,
        tracks: List[TrackedObject],
        frame_idx: int,
        timestamp: float,
        color_features: Optional[Dict[int, np.ndarray]] = None,
    ) -> None:
        """
        Assign persistent match identities to active tracks for the current frame.
        Mutates TrackedObject with persistent_id and persistent_confidence.
        """
        color_features = color_features or {}

        # 1. Update already mapped tracks
        unmapped_tracks: List[TrackedObject] = []
        for t in tracks:
            p_id = self.track_to_persistent.get(t.track_id)
            if p_id and p_id in self.players:
                player = self.players[p_id]
                self._update_player_state(player, t, frame_idx, timestamp, color_features.get(t.track_id))
                t.persistent_id = p_id
                t.persistent_confidence = player.confidence
                t.persistent_level = player.confidence_level
            else:
                unmapped_tracks.append(t)

        # 2. Attempt association for newly observed temporary track IDs
        for t in unmapped_tracks:
            team = t.team or "unknown"
            role = t.class_name if t.class_name in ("referee", "goalkeeper") else "player"
            if team == "referee" or role == "referee":
                role = "referee"
                team = "referee"

            t_color = color_features.get(t.track_id)

            # Find best candidate amongst currently inactive persistent identities
            best_match_id: Optional[str] = None
            best_score: float = 0.0

            # Only match against players who are NOT active in this same frame
            active_p_ids = {
                self.track_to_persistent[other.track_id]
                for other in tracks
                if other.track_id in self.track_to_persistent
            }

            for p_id, p in self.players.items():
                if p_id in active_p_ids:
                    continue  # Already active on pitch in this frame

                # Strict referee separation: Referees can NEVER match players, and vice versa
                if role == "referee" and p.role != "referee":
                    continue
                if role != "referee" and p.role == "referee":
                    continue

                # Strict team constraint: Never match players across different teams
                if role != "referee":
                    if p.team != team and p.team != "unknown" and team != "unknown":
                        continue

                # Temporal gap constraint
                time_gap = timestamp - p.last_timestamp
                if time_gap < 0 or time_gap > self.max_time_gap_seconds:
                    continue

                score = self._compute_reid_score(p, t, time_gap, t_color)
                if score > best_score:
                    best_score = score
                    best_match_id = p_id

            if best_match_id and best_score >= self.med_conf_thresh:
                # Association accepted
                level = "high" if best_score >= self.high_conf_thresh else "medium"
                player = self.players[best_match_id]
                player.associated_track_ids.add(t.track_id)
                player.confidence = round((player.confidence + best_score) / 2.0, 3)
                player.confidence_level = level
                self.track_to_persistent[t.track_id] = best_match_id

                self._update_player_state(player, t, frame_idx, timestamp, t_color)
                t.persistent_id = best_match_id
                t.persistent_confidence = player.confidence
                t.persistent_level = level
                logger.info(
                    f"Re-ID match: Temp track #{t.track_id} -> Persistent {best_match_id} "
                    f"({level} confidence: {best_score:.2f}, gap: {time_gap:.1f}s)"
                )
            else:
                # Allocate new persistent identity with role-specific prefixes
                if role == "referee":
                    new_pid = f"R{self._next_ref_counter:02d}"
                    self._next_ref_counter += 1
                elif team in ("team_a", "team_b"):
                    new_pid = f"P{self._next_player_counter:02d}"
                    self._next_player_counter += 1
                else:
                    new_pid = f"U{self._next_unknown_counter:02d}"
                    self._next_unknown_counter += 1

                new_player = PersistentPlayer(
                    persistent_id=new_pid,
                    team=team,
                    role=role,
                    associated_track_ids={t.track_id},
                    last_frame_idx=frame_idx,
                    last_timestamp=timestamp,
                    last_position=t.bottom_center,
                    last_velocity=(0.0, 0.0),
                    color_feature=t_color,
                    confidence=1.0,
                    confidence_level="high",
                    total_frames_active=1,
                )
                self.players[new_pid] = new_player
                self.track_to_persistent[t.track_id] = new_pid

                t.persistent_id = new_pid
                t.persistent_confidence = 1.0
                t.persistent_level = "high"

    def _compute_reid_score(
        self,
        player: PersistentPlayer,
        candidate_track: TrackedObject,
        time_gap: float,
        candidate_color: Optional[np.ndarray],
    ) -> float:
        """
        Compute holistic Re-ID association score combining appearance and spatial plausibility.
        Uses damped velocity projection to prevent motion divergence over tracking gaps.
        """
        # 1. Spatial Motion Plausibility with exponential velocity damping
        curr_pos = candidate_track.bottom_center
        gap = max(0.01, time_gap)
        vel_decay = float(np.exp(-0.45 * min(gap, 10.0)))
        
        pred_x = player.last_position[0] + player.last_velocity[0] * min(5.0, gap * 10.0) * vel_decay
        pred_y = player.last_position[1] + player.last_velocity[1] * min(5.0, gap * 10.0) * vel_decay

        spatial_disp = float(np.hypot(curr_pos[0] - pred_x, curr_pos[1] - pred_y))
        max_allowed_dist = max(100.0, 180.0 * min(gap, 4.0))
        spatial_sim = max(0.0, 1.0 - (spatial_disp / max_allowed_dist))

        # 2. Appearance Color Similarity (Euclidean distance on dominant jersey RGB)
        if player.color_feature is not None and candidate_color is not None:
            c_dist = float(np.linalg.norm(player.color_feature - candidate_color))
            color_sim = max(0.0, 1.0 - (c_dist / 140.0))
        else:
            color_sim = 0.5  # Neutral if appearance is unextracted

        # 3. Role/Class Consistency
        role_sim = 1.0 if player.team == candidate_track.team else (0.7 if candidate_track.team == "unknown" else 0.0)

        # Weighted combination: 50% appearance, 35% spatial motion, 15% role
        combined_score = 0.50 * color_sim + 0.35 * spatial_sim + 0.15 * role_sim
        return float(np.clip(combined_score, 0.0, 1.0))

    def _update_player_state(
        self,
        player: PersistentPlayer,
        track: TrackedObject,
        frame_idx: int,
        timestamp: float,
        color_feature: Optional[np.ndarray],
    ) -> None:
        """Update historical position, velocity, and appearance for an active player."""
        old_pos = player.last_position
        new_pos = track.bottom_center

        vx = new_pos[0] - old_pos[0]
        vy = new_pos[1] - old_pos[1]

        player.last_frame_idx = frame_idx
        player.last_timestamp = timestamp
        player.last_position = new_pos
        player.last_velocity = (vx, vy)
        player.total_frames_active += 1

        if track.team and track.team != "unknown":
            player.team = track.team
        if track.class_name and track.class_name != "unknown":
            player.role = track.class_name

        # Exponential moving average update for appearance vector
        if color_feature is not None:
            if player.color_feature is None:
                player.color_feature = color_feature.copy()
            else:
                player.color_feature = 0.85 * player.color_feature + 0.15 * color_feature

    def get_summary(self) -> Dict[str, Any]:
        """Compile summary statistics reconciling persistent players, teams, referees, and tracklets."""
        total_temp_tracks = len(self.track_to_persistent)

        # Football players: distinct persistent entities assigned to teams or unassigned players
        team_a_count = sum(1 for p in self.players.values() if p.team == "team_a" and p.role != "referee")
        team_b_count = sum(1 for p in self.players.values() if p.team == "team_b" and p.role != "referee")
        unknown_players = sum(1 for p in self.players.values() if p.team == "unknown" and p.role != "referee")
        total_persistent_players = team_a_count + team_b_count + unknown_players

        # Referees: strictly distinct from teams
        ref_count = sum(1 for p in self.players.values() if p.role == "referee" or p.team == "referee")
        gk_count = sum(1 for p in self.players.values() if p.role == "goalkeeper")

        durations = [p.total_frames_active for p in self.players.values()]
        avg_active_frames = float(np.mean(durations)) if durations else 0.0

        return {
            "total_generated_track_ids": total_temp_tracks,
            "estimated_unique_players": total_persistent_players,
            "team_a_players": team_a_count,
            "team_b_players": team_b_count,
            "unknown_players": unknown_players,
            "referees": ref_count,
            "goalkeepers": gk_count,
            "total_persistent_identities": len(self.players),
            "average_frames_tracked_per_player": round(avg_active_frames, 1),
            "reid_players": {p_id: p.to_dict() for p_id, p in self.players.items()},
        }
