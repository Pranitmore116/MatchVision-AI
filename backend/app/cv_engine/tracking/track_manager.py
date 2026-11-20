"""
Track manager for statistics, continuity, and lifecycle analysis.
"""
from typing import Dict, List, Any, Optional
from .tracker_interface import TrackedObject


class TrackManager:
    """Aggregates tracking history, lifecycle statistics, and trajectory data."""

    def __init__(self):
        # Map: track_id -> List[TrackedObject]
        self.track_records: Dict[int, List[TrackedObject]] = {}
        self.total_unique_tracks = 0
        self.team_assignments: Dict[int, str] = {}

    def record_frame_tracks(self, active_tracks: List[TrackedObject]) -> None:
        """Record all active tracks observed in a frame."""
        for track in active_tracks:
            tid = track.track_id
            if tid not in self.track_records:
                self.track_records[tid] = []
                self.total_unique_tracks += 1

            # If team assigned previously, propagate
            if tid in self.team_assignments and not track.team:
                track.team = self.team_assignments[tid]
            elif track.team:
                self.team_assignments[tid] = track.team

            self.track_records[tid].append(track)

    def assign_team(self, track_id: int, team_name: str) -> None:
        """Set or update persistent team assignment for a track ID."""
        self.team_assignments[track_id] = team_name
        if track_id in self.track_records:
            for item in self.track_records[track_id]:
                item.team = team_name

    def get_track_summary(self) -> Dict[str, Any]:
        """Compute holistic tracking metrics."""
        if not self.track_records:
            return {
                "unique_tracks": 0,
                "average_duration_frames": 0.0,
                "max_duration_frames": 0,
                "team_distribution": {},
                "tracks": [],
            }

        durations = [len(records) for records in self.track_records.values()]

        # 1. Diagnostic tracklet count by team
        raw_tracklet_counts = {}
        for team in self.team_assignments.values():
            raw_tracklet_counts[team] = raw_tracklet_counts.get(team, 0) + 1

        # 2. Consolidated persistent identity count by team (Reconciled with Re-ID)
        persistent_team_map: Dict[str, str] = {}
        tracks_list = []

        for tid, records in self.track_records.items():
            if not records:
                continue
            first_rec = records[0]
            last_rec = records[-1]
            avg_conf = sum(r.confidence for r in records) / len(records)
            team = self.team_assignments.get(tid, last_rec.team or first_rec.team or "unknown")
            role = last_rec.class_name or first_rec.class_name or "player"
            pid = last_rec.persistent_id or f"P{tid:02d}"
            disp_id = last_rec.display_label or last_rec.display_id or pid

            if role == "referee" or team == "referee":
                role = "referee"
                team = "referee"

            # Register consolidated identity for persistent distribution
            if pid not in persistent_team_map:
                persistent_team_map[pid] = team

            tracks_list.append({
                "track_id": tid,
                "display_id": disp_id,
                "persistent_id": pid,
                "team": team,
                "class_name": role,
                "duration_frames": len(records),
                "first_frame": first_rec.frame_idx,
                "last_frame": last_rec.frame_idx,
                "avg_confidence": round(avg_conf, 2),
                "speed_instant": last_rec.speed_instant,
                "distance_cumulative": last_rec.distance_cumulative,
            })
        tracks_list.sort(key=lambda x: x["duration_frames"], reverse=True)

        # Build clean team distribution based on distinct persistent identities
        persistent_distribution = {
            "Team A": sum(1 for t in persistent_team_map.values() if t in ("team_a", "Team A")),
            "Team B": sum(1 for t in persistent_team_map.values() if t in ("team_b", "Team B")),
        }
        ref_count = sum(1 for t in persistent_team_map.values() if t in ("referee", "Referee"))
        if ref_count > 0:
            persistent_distribution["Referee"] = ref_count

        unknown_count = sum(1 for t in persistent_team_map.values() if t in ("unknown", "Unknown", None))
        if unknown_count > 0:
            persistent_distribution["Unknown"] = unknown_count

        return {
            "unique_tracks": self.total_unique_tracks,
            "average_duration_frames": round(sum(durations) / len(durations), 1) if durations else 0.0,
            "max_duration_frames": max(durations) if durations else 0,
            "team_distribution": persistent_distribution,
            "tracklet_team_distribution": raw_tracklet_counts,
            "tracks": tracks_list,
        }

    def get_trajectory(self, track_id: int) -> List[Dict[str, Any]]:
        """Return sequential path for a given track."""
        records = self.track_records.get(track_id, [])
        return [
            {
                "frame_idx": r.frame_idx,
                "timestamp": r.timestamp,
                "center": r.center,
                "bottom_center": r.bottom_center,
                "bbox": r.bbox,
            }
            for r in records
        ]
