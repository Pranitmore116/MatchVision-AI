"""
Two-Layer Player Tracking and Persistent Identity (Re-ID) Engine.
Maintains Layer A (temporary ByteTrack IDs) and Layer B (persistent match identities).
"""
from typing import List, Dict, Any, Optional, Tuple, Set
from dataclasses import dataclass, field
from collections import Counter
import numpy as np

from .tracker_interface import TrackedObject
from ..utilities.logging_utils import get_cv_logger

logger = get_cv_logger("player_reid")


@dataclass
class PersistentPlayer:
    """Represents a unique real-world match participant across the match."""
    persistent_id: str             # e.g. 'P01', 'P02', 'R01', 'U01'
    team: str                      # 'team_a', 'team_b', 'referee', 'unknown'
    role: str = "player"           # 'player', 'referee', 'goalkeeper', 'unknown'
    associated_track_ids: Set[int] = field(default_factory=set)
    first_frame_idx: int = 0
    last_frame_idx: int = 0
    last_timestamp: float = 0.0
    last_position: Tuple[float, float] = (0.0, 0.0)      # (bottom_x, bottom_y)
    last_pitch_position: Optional[Tuple[float, float]] = None
    last_velocity: Tuple[float, float] = (0.0, 0.0)      # (vx, vy)
    color_feature: Optional[np.ndarray] = None           # 6D upper+lower RGB feature vector
    confidence: float = 1.0
    confidence_level: str = "high"                       # 'high', 'medium', 'low'
    total_frames_active: int = 0
    confirmed: bool = False
    active_frames: Set[int] = field(default_factory=set)
    team_votes: Counter = field(default_factory=Counter)
    role_votes: Counter = field(default_factory=Counter)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "persistent_id": self.persistent_id,
            "team": self.team,
            "role": self.role,
            "confirmed": self.confirmed,
            "associated_track_ids": sorted(list(self.associated_track_ids)),
            "first_frame_idx": self.first_frame_idx,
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
    using multi-zone appearance embeddings, team constraints, pitch coordinates,
    camera-cut awareness, and post-pass non-overlapping tracklet consolidation.
    """

    def __init__(
        self,
        max_time_gap_seconds: float = 45.0,
        high_conf_thresh: float = 0.75,
        med_conf_thresh: float = 0.56,
        min_confirm_frames: int = 10,
    ):
        self.max_time_gap_seconds = max_time_gap_seconds
        self.high_conf_thresh = high_conf_thresh
        self.med_conf_thresh = med_conf_thresh
        self.min_confirm_frames = min_confirm_frames

        self.players: Dict[str, PersistentPlayer] = {}         # persistent_id -> PersistentPlayer
        self.track_to_persistent: Dict[int, str] = {}           # track_id -> persistent_id
        self._next_player_counter: int = 1
        self._next_ref_counter: int = 1
        self._next_unknown_counter: int = 1
        self._cut_cooldown: int = 0

    def reset(self) -> None:
        """Clear all persistent identities and state."""
        self.players.clear()
        self.track_to_persistent.clear()
        self._next_player_counter = 1
        self._next_ref_counter = 1
        self._next_unknown_counter = 1
        self._cut_cooldown = 0

    def update_frame_identities(
        self,
        tracks: List[TrackedObject],
        frame_idx: int,
        timestamp: float,
        color_features: Optional[Dict[int, np.ndarray]] = None,
        is_camera_cut: bool = False,
        pitch_positions: Optional[Dict[int, Tuple[float, float]]] = None,
    ) -> None:
        """
        Assign persistent match identities to active tracks for the current frame.
        Mutates TrackedObject with persistent_id and persistent_confidence.
        """
        color_features = color_features or {}
        pitch_positions = pitch_positions or {}

        if is_camera_cut:
            self._cut_cooldown = 8
        elif self._cut_cooldown > 0:
            self._cut_cooldown -= 1

        # 1. Update already mapped tracks
        unmapped_tracks: List[TrackedObject] = []
        for t in tracks:
            p_id = self.track_to_persistent.get(t.track_id)
            if p_id and p_id in self.players:
                player = self.players[p_id]
                self._update_player_state(
                    player,
                    t,
                    frame_idx,
                    timestamp,
                    color_features.get(t.track_id),
                    pitch_positions.get(t.track_id),
                )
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
            t_pitch = pitch_positions.get(t.track_id)

            best_match_id: Optional[str] = None
            best_score: float = 0.0

            active_p_ids = {
                self.track_to_persistent[other.track_id]
                for other in tracks
                if other.track_id in self.track_to_persistent
            }

            for p_id, p in self.players.items():
                if p_id in active_p_ids:
                    continue  # Never merge two identities visible simultaneously in the same frame

                # Strict referee separation
                if role == "referee" and p.role != "referee":
                    continue
                if role != "referee" and p.role == "referee":
                    continue

                # Strict team constraint
                if role != "referee":
                    if p.team != team and p.team != "unknown" and team != "unknown":
                        continue

                # Temporal gap constraint
                time_gap = timestamp - p.last_timestamp
                if time_gap < 0 or time_gap > self.max_time_gap_seconds:
                    continue

                score = self._compute_reid_score(
                    p,
                    t,
                    time_gap,
                    t_color,
                    t_pitch,
                    relax_pixel_spatial=(self._cut_cooldown > 0 or time_gap > 1.2),
                )
                if score > best_score:
                    best_score = score
                    best_match_id = p_id

            if best_match_id and best_score >= self.med_conf_thresh:
                level = "high" if best_score >= self.high_conf_thresh else "medium"
                player = self.players[best_match_id]
                player.associated_track_ids.add(t.track_id)
                player.confidence = round((player.confidence + best_score) / 2.0, 3)
                player.confidence_level = level
                self.track_to_persistent[t.track_id] = best_match_id

                self._update_player_state(player, t, frame_idx, timestamp, t_color, t_pitch)
                t.persistent_id = best_match_id
                t.persistent_confidence = player.confidence
                t.persistent_level = level
            else:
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
                    first_frame_idx=frame_idx,
                    last_frame_idx=frame_idx,
                    last_timestamp=timestamp,
                    last_position=t.bottom_center,
                    last_pitch_position=t_pitch,
                    last_velocity=(0.0, 0.0),
                    color_feature=t_color.copy() if t_color is not None else None,
                    confidence=1.0,
                    confidence_level="high",
                    total_frames_active=1,
                    confirmed=True,
                    active_frames={frame_idx},
                )
                if team != "unknown":
                    new_player.team_votes[team] += 1
                if role != "unknown":
                    new_player.role_votes[role] += 1

                self.players[new_pid] = new_player
                self.track_to_persistent[t.track_id] = new_pid

                t.persistent_id = new_pid
                t.persistent_confidence = 1.0
                t.persistent_level = "high"

    def _compute_appearance_similarity(
        self,
        feat_a: Optional[np.ndarray],
        feat_b: Optional[np.ndarray],
    ) -> float:
        """
        Compute illumination-tolerant similarity [0..1] between 3D or 6D RGB vectors,
        blending raw RGB distance with mean-normalized chroma similarity across shots.
        """
        if feat_a is None or feat_b is None:
            return 0.5

        def zone_sim(va: np.ndarray, vb: np.ndarray) -> float:
            raw_dist = float(np.linalg.norm(va - vb))
            raw_s = max(0.0, 1.0 - (raw_dist / 135.0))
            na = va / (float(np.linalg.norm(va)) + 1e-5)
            nb = vb / (float(np.linalg.norm(vb)) + 1e-5)
            cos_s = max(0.0, float(np.dot(na, nb)))
            return 0.55 * raw_s + 0.45 * cos_s

        n = min(len(feat_a), len(feat_b))
        if n >= 6:
            upper_s = zone_sim(feat_a[:3], feat_b[:3])
            lower_s = zone_sim(feat_a[3:6], feat_b[3:6])
            return 0.65 * upper_s + 0.35 * lower_s
        return zone_sim(feat_a[:3], feat_b[:3])

    def _compute_reid_score(
        self,
        player: PersistentPlayer,
        candidate_track: TrackedObject,
        time_gap: float,
        candidate_color: Optional[np.ndarray],
        candidate_pitch: Optional[Tuple[float, float]] = None,
        relax_pixel_spatial: bool = False,
    ) -> float:
        """
        Compute Re-ID score combining appearance embedding, team/role consistency,
        and spatial plausibility (using calibrated pitch distance during camera cuts).
        """
        color_sim = self._compute_appearance_similarity(player.color_feature, candidate_color)
        role_sim = (
            1.0
            if player.team == candidate_track.team
            else (0.7 if candidate_track.team == "unknown" or player.team == "unknown" else 0.0)
        )

        # Prefer calibrated pitch coordinates when available across cuts/gaps
        if relax_pixel_spatial:
            if player.last_pitch_position is not None and candidate_pitch is not None:
                pitch_disp = float(
                    np.hypot(
                        candidate_pitch[0] - player.last_pitch_position[0],
                        candidate_pitch[1] - player.last_pitch_position[1],
                    )
                )
                max_pitch_reach = max(12.0, 9.0 * min(max(time_gap, 1.0), 6.0))
                spatial_sim = max(0.0, 1.0 - (pitch_disp / max_pitch_reach))
                return float(np.clip(0.55 * color_sim + 0.25 * spatial_sim + 0.20 * role_sim, 0.0, 1.0))

            # Pure appearance + team/role matching right after camera angle jump
            return float(np.clip(0.75 * color_sim + 0.25 * role_sim, 0.0, 1.0))

        # Smooth camera motion: use damped velocity pixel prediction
        curr_pos = candidate_track.bottom_center
        gap = max(0.01, time_gap)
        vel_decay = float(np.exp(-0.45 * min(gap, 10.0)))
        pred_x = player.last_position[0] + player.last_velocity[0] * min(5.0, gap * 10.0) * vel_decay
        pred_y = player.last_position[1] + player.last_velocity[1] * min(5.0, gap * 10.0) * vel_decay

        spatial_disp = float(np.hypot(curr_pos[0] - pred_x, curr_pos[1] - pred_y))
        max_allowed_dist = max(110.0, 200.0 * min(gap, 4.0))
        spatial_sim = max(0.0, 1.0 - (spatial_disp / max_allowed_dist))

        combined_score = 0.50 * color_sim + 0.35 * spatial_sim + 0.15 * role_sim
        return float(np.clip(combined_score, 0.0, 1.0))

    def _update_player_state(
        self,
        player: PersistentPlayer,
        track: TrackedObject,
        frame_idx: int,
        timestamp: float,
        color_feature: Optional[np.ndarray],
        pitch_pos: Optional[Tuple[float, float]] = None,
    ) -> None:
        """Update historical position, velocity, majority team/role votes, and appearance."""
        old_pos = player.last_position
        new_pos = track.bottom_center

        vx = new_pos[0] - old_pos[0]
        vy = new_pos[1] - old_pos[1]

        player.last_frame_idx = frame_idx
        player.last_timestamp = timestamp
        player.last_position = new_pos
        if pitch_pos is not None:
            player.last_pitch_position = pitch_pos
        player.last_velocity = (vx, vy)
        player.active_frames.add(frame_idx)
        player.total_frames_active = len(player.active_frames)
        player.confirmed = player.total_frames_active >= self.min_confirm_frames

        if track.team and track.team != "unknown":
            player.team_votes[track.team] += 1
            player.team = player.team_votes.most_common(1)[0][0]
        if track.class_name and track.class_name != "unknown":
            player.role_votes[track.class_name] += 1
            player.role = player.role_votes.most_common(1)[0][0]
            if player.role == "referee":
                player.team = "referee"

        # Exponential moving average update for appearance vector
        if color_feature is not None:
            if player.color_feature is None or len(player.color_feature) != len(color_feature):
                player.color_feature = color_feature.copy()
            else:
                player.color_feature = 0.85 * player.color_feature + 0.15 * color_feature

    def consolidate_identities(self) -> Dict[str, str]:
        """
        Post-processing consolidation pass:
        1. Reconciles majority team/role votes cleanly.
        2. Merges non-overlapping fragmented identities of the same team/role with high appearance similarity.
        3. Marks short-lived noisy tracks (< min_confirm_frames) as unconfirmed.
        4. Re-indexes clean prefixes (P01..Pn, R01..Rm, U01..Uk) so prefixes always match true role.
        Returns old_pid -> new_pid mapping for syncing frame/track records.
        """
        if not self.players:
            return {}

        id_map: Dict[str, str] = {pid: pid for pid in self.players}

        # Step 1: Resolve final majority team/role per record
        for p in self.players.values():
            if p.role_votes:
                p.role = p.role_votes.most_common(1)[0][0]
            if p.role == "referee":
                p.team = "referee"
            elif p.team_votes:
                non_ref = [(k, v) for k, v in p.team_votes.items() if k != "referee"]
                if non_ref:
                    p.team = max(non_ref, key=lambda kv: kv[1])[0]

        # Step 2: Best-first merge of non-overlapping fragments of same team & role across cuts/gaps
        sorted_pids = sorted(
            self.players.keys(),
            key=lambda pid: (self.players[pid].first_frame_idx, -self.players[pid].total_frames_active),
        )
        merged_into: Dict[str, str] = {}

        # Build all valid non-overlapping merge pairs ranked by appearance similarity descending
        candidate_pairs: List[Tuple[float, str, str]] = []
        for i in range(len(sorted_pids)):
            p_early_id = sorted_pids[i]
            p_early = self.players[p_early_id]
            for j in range(i + 1, len(sorted_pids)):
                p_late_id = sorted_pids[j]
                p_late = self.players[p_late_id]

                # Check true frame-level collision instead of coarse [first..last] bounds
                if len(p_early.active_frames & p_late.active_frames) > 1:
                    continue

                if p_late.role != p_early.role:
                    continue
                if p_late.role != "referee" and p_late.team != p_early.team:
                    continue

                sim = self._compute_appearance_similarity(p_early.color_feature, p_late.color_feature)
                thresh = 0.58 if p_late.role in ("referee", "goalkeeper") else 0.68
                if sim >= thresh:
                    candidate_pairs.append((sim, p_early_id, p_late_id))

        candidate_pairs.sort(key=lambda x: -x[0])

        def resolve_root(pid: str) -> str:
            while pid in merged_into:
                pid = merged_into[pid]
            return pid

        for sim, early_id, late_id in candidate_pairs:
            root_early = resolve_root(early_id)
            root_late = resolve_root(late_id)
            if root_early == root_late:
                continue

            target = self.players[root_early]
            cand = self.players[root_late]

            # Re-verify merged frame sets do not collide
            if len(target.active_frames & cand.active_frames) > 1:
                continue

            target.associated_track_ids.update(cand.associated_track_ids)
            target.first_frame_idx = min(target.first_frame_idx, cand.first_frame_idx)
            target.last_frame_idx = max(target.last_frame_idx, cand.last_frame_idx)
            target.last_timestamp = max(target.last_timestamp, cand.last_timestamp)
            target.active_frames.update(cand.active_frames)
            target.total_frames_active = len(target.active_frames)
            target.team_votes.update(cand.team_votes)
            target.role_votes.update(cand.role_votes)
            target.confidence = round((target.confidence + sim) / 2.0, 3)
            merged_into[root_late] = root_early

        # Apply merges
        for old_pid, new_root in merged_into.items():
            if old_pid in self.players:
                del self.players[old_pid]
            for tid, mapped_pid in list(self.track_to_persistent.items()):
                if mapped_pid == old_pid:
                    self.track_to_persistent[tid] = new_root
            for orig_pid, cur_pid in list(id_map.items()):
                if cur_pid == old_pid:
                    id_map[orig_pid] = new_root

        # Step 3: Filter confirmation (when clip >= 20 frames) & normalize clean role prefixes
        max_frame_seen = max((p.last_frame_idx for p in self.players.values()), default=0)
        apply_duration_filter = max_frame_seen >= 20

        new_players: Dict[str, PersistentPlayer] = {}
        p_idx, r_idx, u_idx = 1, 1, 1
        rename_map: Dict[str, str] = {}

        ordered = sorted(
            self.players.values(),
            key=lambda p: (
                -int((not apply_duration_filter) or p.total_frames_active >= self.min_confirm_frames),
                p.first_frame_idx,
                -p.total_frames_active,
            ),
        )
        for p in ordered:
            p.confirmed = (not apply_duration_filter) or (p.total_frames_active >= self.min_confirm_frames)
            if not p.confirmed or p.team == "unknown":
                clean_id = f"U{u_idx:02d}"
                u_idx += 1
            elif p.role == "referee" or p.team == "referee":
                p.role = "referee"
                p.team = "referee"
                clean_id = f"R{r_idx:02d}"
                r_idx += 1
            else:
                clean_id = f"P{p_idx:02d}"
                p_idx += 1

            old_id = p.persistent_id
            p.persistent_id = clean_id
            rename_map[old_id] = clean_id
            new_players[clean_id] = p

        self.players = new_players
        for tid, cur_pid in list(self.track_to_persistent.items()):
            self.track_to_persistent[tid] = rename_map.get(cur_pid, cur_pid)

        final_remap: Dict[str, str] = {}
        for orig_pid, root_pid in id_map.items():
            final_remap[orig_pid] = rename_map.get(root_pid, root_pid)

        return final_remap

    def get_summary(self) -> Dict[str, Any]:
        """Compile summary statistics using confirmed persistent identities only."""
        total_temp_tracks = len(self.track_to_persistent)

        confirmed_players = [
            p for p in self.players.values()
            if p.confirmed and p.role != "referee" and p.team in ("team_a", "team_b")
        ]
        confirmed_refs = [
            p for p in self.players.values()
            if p.confirmed and (p.role == "referee" or p.team == "referee")
        ]
        confirmed_gks = [p for p in confirmed_players if p.role == "goalkeeper"]
        unconfirmed_or_unknown = [
            p for p in self.players.values()
            if p not in confirmed_players and p not in confirmed_refs
        ]

        team_a_count = sum(1 for p in confirmed_players if p.team == "team_a")
        team_b_count = sum(1 for p in confirmed_players if p.team == "team_b")
        unknown_players_count = len(unconfirmed_or_unknown)
        total_persistent_players = team_a_count + team_b_count + unknown_players_count
        ref_count = len(confirmed_refs)
        gk_count = len(confirmed_gks)

        durations = [p.total_frames_active for p in confirmed_players + confirmed_refs]
        avg_active_frames = float(np.mean(durations)) if durations else 0.0

        return {
            "total_generated_track_ids": total_temp_tracks,
            "estimated_unique_players": total_persistent_players,
            "team_a_players": team_a_count,
            "team_b_players": team_b_count,
            "unknown_players": unknown_players_count,
            "referees": ref_count,
            "goalkeepers": gk_count,
            "total_persistent_identities": total_persistent_players + ref_count,
            "average_frames_tracked_per_player": round(avg_active_frames, 1),
            "reid_players": {p_id: p.to_dict() for p_id, p in self.players.items()},
        }
