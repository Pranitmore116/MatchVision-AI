"""
ByteTrack multi-object tracking implementation.
Specialized for soccer player and ball tracking with two-stage association.
"""
from typing import List, Tuple, Dict, Optional, Set
import numpy as np

from .tracker_interface import BaseTracker, TrackedObject, TrackState
from ..detection.detector_interface import Detection
from ..utilities.geometry import box_iou, batch_box_iou
from ..utilities.logging_utils import get_cv_logger

logger = get_cv_logger("bytetrack")


class SingleTrack:
    """Internal track state representation."""

    def __init__(
        self,
        track_id: int,
        detection: Detection,
        frame_idx: int,
        timestamp: float,
        max_history: int = 50
    ):
        self.track_id = track_id
        self.class_name = detection.class_name
        self.bbox = list(detection.bbox)
        self.confidence = detection.confidence
        self.frame_idx = frame_idx
        self.timestamp = timestamp
        self.state = TrackState.NEW
        self.team: Optional[str] = None
        self.history: List[Tuple[float, float]] = []
        self.max_history = max_history

        # Bookkeeping
        self.start_frame = frame_idx
        self.hits = 1
        self.time_since_update = 0

        # Velocity estimates (dx, dy)
        self.velocity = (0.0, 0.0)

        # Append initial center
        self._record_history()

    def update(self, detection: Detection, frame_idx: int, timestamp: float) -> None:
        """Update track with a newly matched detection."""
        old_center = ((self.bbox[0] + self.bbox[2]) / 2.0, (self.bbox[1] + self.bbox[3]) / 2.0)
        
        self.bbox = list(detection.bbox)
        self.confidence = detection.confidence
        self.frame_idx = frame_idx
        self.timestamp = timestamp
        self.hits += 1
        self.time_since_update = 0

        if self.state == TrackState.NEW and self.hits >= 2:
            self.state = TrackState.TRACKED
        elif self.state == TrackState.LOST:
            self.state = TrackState.TRACKED

        # Calculate instantaneous velocity
        new_center = ((self.bbox[0] + self.bbox[2]) / 2.0, (self.bbox[1] + self.bbox[3]) / 2.0)
        self.velocity = (new_center[0] - old_center[0], new_center[1] - old_center[1])

        self._record_history()

    def mark_missed(self) -> None:
        """Record a missed frame and propagate bounding box forward with velocity."""
        self.time_since_update += 1
        # Smoothly coast bounding box forward using current velocity during momentary miss
        if self.state in (TrackState.TRACKED, TrackState.LOST):
            vx, vy = self.velocity
            vx = float(np.clip(vx, -20.0, 20.0))
            vy = float(np.clip(vy, -20.0, 20.0))
            self.bbox = [
                self.bbox[0] + vx,
                self.bbox[1] + vy,
                self.bbox[2] + vx,
                self.bbox[3] + vy,
            ]
            self._record_history()

        if self.time_since_update > 1 and self.state == TrackState.TRACKED:
            self.state = TrackState.LOST

    def _record_history(self) -> None:
        cx = (self.bbox[0] + self.bbox[2]) / 2.0
        cy = (self.bbox[1] + self.bbox[3]) / 2.0
        self.history.append((cx, cy))
        if len(self.history) > self.max_history:
            self.history.pop(0)

    def to_tracked_object(self) -> TrackedObject:
        """Convert to public TrackedObject dataclass."""
        return TrackedObject(
            track_id=self.track_id,
            class_name=self.class_name,
            bbox=list(self.bbox),
            confidence=self.confidence,
            frame_idx=self.frame_idx,
            timestamp=self.timestamp,
            state=self.state,
            team=self.team,
            history=list(self.history),
            start_frame=self.start_frame,
            hits=self.hits,
            time_since_update=self.time_since_update,
        )


class ByteTrackTracker(BaseTracker):
    """
    ByteTrack: Multi-Object Tracking by Associating Every Detection Box.
    Uses high-confidence detections first, then low-confidence detections
    to recover occluded or blurry soccer players.
    """

    def __init__(
        self,
        high_conf_thresh: float = 0.35,
        low_conf_thresh: float = 0.12,
        match_thresh: float = 0.45,
        max_lost_frames: int = 45,
        max_history: int = 50,
        max_coast_frames: int = 2,
    ):
        self.high_conf_thresh = high_conf_thresh
        self.low_conf_thresh = low_conf_thresh
        self.match_thresh = match_thresh
        self.max_lost_frames = max_lost_frames
        self.max_history = max_history
        self.max_coast_frames = max_coast_frames

        self.next_track_id = 1
        self.tracks: List[SingleTrack] = []

    def reset(self) -> None:
        """Clear all tracks and reset ID counter."""
        self.next_track_id = 1
        self.tracks.clear()

    def update(
        self,
        detections: List[Detection],
        frame_idx: int,
        timestamp: float,
        camera_shift: Tuple[float, float] = (0.0, 0.0),
        is_camera_cut: bool = False,
    ) -> List[TrackedObject]:
        """
        Process detections for the current frame with ByteTrack two-stage association
        plus global camera-pan compensation and camera-cut ghost suppression.
        """
        cam_dx, cam_dy = camera_shift

        if is_camera_cut:
            # Expire ghost tracks from the previous camera shot so they don't coast or mis-associate
            for t in self.tracks:
                if t.state != TrackState.REMOVED:
                    t.state = TrackState.LOST
                    t.time_since_update = max(t.time_since_update + 1, self.max_coast_frames + 1)
                    t.velocity = (0.0, 0.0)
        elif abs(cam_dx) > 0.25 or abs(cam_dy) > 0.25:
            # Shift active/lost bounding boxes by global background camera motion before IoU/proximity matching
            for t in self.tracks:
                if t.state != TrackState.REMOVED:
                    t.bbox = [
                        t.bbox[0] + cam_dx,
                        t.bbox[1] + cam_dy,
                        t.bbox[2] + cam_dx,
                        t.bbox[3] + cam_dy,
                    ]

        # Split detections into high and low confidence groups
        det_high: List[Detection] = []
        det_low: List[Detection] = []

        for d in detections:
            if d.confidence >= self.high_conf_thresh:
                det_high.append(d)
            elif d.confidence >= self.low_conf_thresh:
                det_low.append(d)

        # Active tracked or lost candidates for matching
        active_tracks = [t for t in self.tracks if t.state != TrackState.REMOVED]

        # Stage 1: Associate High-Confidence Detections with Active Tracks
        matched_tracks_1, unmatched_tracks_1, unmatched_det_high = self._linear_assignment(
            active_tracks, det_high, threshold=self.match_thresh
        )

        # Update matched tracks from stage 1
        for t_idx, d_idx in matched_tracks_1:
            active_tracks[t_idx].update(det_high[d_idx], frame_idx, timestamp)

        # Stage 2: Associate Low-Confidence Detections with Remaining Unmatched Tracks
        # (Rescues distant, occluded, or motion-blurred players)
        remaining_tracks = [active_tracks[i] for i in unmatched_tracks_1]
        matched_tracks_2, unmatched_tracks_2, _ = self._linear_assignment(
            remaining_tracks, det_low, threshold=0.18  # forgiving threshold for distant/unclear players
        )

        for t_idx, d_idx in matched_tracks_2:
            remaining_tracks[t_idx].update(det_low[d_idx], frame_idx, timestamp)

        # Mark unmatched tracks as missed
        for i in unmatched_tracks_2:
            remaining_tracks[i].mark_missed()

        # Stage 3: Initialize New Tracks from Unmatched High-Confidence Detections
        for d_idx in unmatched_det_high:
            d = det_high[d_idx]
            new_track = SingleTrack(
                track_id=self.next_track_id,
                detection=d,
                frame_idx=frame_idx,
                timestamp=timestamp,
                max_history=self.max_history
            )
            self.next_track_id += 1
            self.tracks.append(new_track)

        # Stage 4: Expire stale lost tracks & suppress duplicate NEW / overlapping coasting outputs
        live_candidates = [
            t for t in self.tracks
            if t.state != TrackState.REMOVED and (t.time_since_update <= self.max_lost_frames)
        ]
        # Established tracks (TRACKED/LOST with high hits) always outrank newly spawned NEW tracks
        live_candidates.sort(
            key=lambda t: (1 if t.state == TrackState.NEW else 0, t.time_since_update, -t.hits, t.track_id)
        )

        kept_tracks: List[SingleTrack] = []
        suppressed_output_ids: Set[int] = set()
        for cand in live_candidates:
            is_dup = False
            if cand.time_since_update <= self.max_coast_frames:
                cx = (cand.bbox[0] + cand.bbox[2]) / 2.0
                cy = (cand.bbox[1] + cand.bbox[3]) / 2.0
                for kept in kept_tracks:
                    if kept.time_since_update > self.max_coast_frames:
                        continue
                    iou = float(box_iou(cand.bbox, kept.bbox))
                    kx = (kept.bbox[0] + kept.bbox[2]) / 2.0
                    ky = (kept.bbox[1] + kept.bbox[3]) / 2.0
                    k_diag = float(np.hypot(kept.bbox[2] - kept.bbox[0], kept.bbox[3] - kept.bbox[1]))
                    dist = float(np.hypot(cx - kx, cy - ky))
                    if iou > 0.45 or dist < max(12.0, 0.35 * k_diag):
                        is_dup = True
                        break
            if is_dup:
                if cand.state == TrackState.NEW or cand.hits <= 2:
                    # Drop redundant newborn duplicate track permanently
                    cand.state = TrackState.REMOVED
                else:
                    # Keep established track alive silently during brief overlap without double-emitting
                    kept_tracks.append(cand)
                    suppressed_output_ids.add(cand.track_id)
            else:
                kept_tracks.append(cand)
        self.tracks = kept_tracks

        # Return all active non-duplicate tracks
        active_output: List[TrackedObject] = []
        for t in self.tracks:
            if t.track_id in suppressed_output_ids:
                continue
            if (t.state == TrackState.TRACKED and t.time_since_update <= self.max_coast_frames) or (
                t.state == TrackState.NEW and t.time_since_update == 0 and t.confidence >= self.high_conf_thresh
            ):
                active_output.append(t.to_tracked_object())

        return active_output

    def _compute_similarity_matrix(
        self,
        tracks: List[SingleTrack],
        detections: List[Detection]
    ) -> np.ndarray:
        """
        Compute scale-aware IoU and center proximity similarity matrix.
        Protects distant players / small boxes where slight displacement causes IoU=0.
        """
        track_boxes = np.array([t.bbox for t in tracks], dtype=np.float32)
        det_boxes = np.array([d.bbox for d in detections], dtype=np.float32)

        iou_matrix = batch_box_iou(track_boxes, det_boxes)
        sim_matrix = np.copy(iou_matrix)

        num_t = len(tracks)
        num_d = len(detections)

        for i in range(num_t):
            t_box = track_boxes[i]
            t_w = max(1.0, float(t_box[2] - t_box[0]))
            t_h = max(1.0, float(t_box[3] - t_box[1]))
            t_cx = (t_box[0] + t_box[2]) / 2.0
            t_cy = (t_box[1] + t_box[3]) / 2.0
            t_diag = float(np.hypot(t_w, t_h))

            for j in range(num_d):
                if iou_matrix[i, j] > 0.15:
                    continue

                d_box = det_boxes[j]
                d_cx = (d_box[0] + d_box[2]) / 2.0
                d_cy = (d_box[1] + d_box[3]) / 2.0
                dist = float(np.hypot(t_cx - d_cx, t_cy - d_cy))

                # Allow association if centers are within 1.6x object scale or 45px
                max_reach = max(t_diag * 1.6, 45.0)
                if dist <= max_reach:
                    proximity = (1.0 - (dist / max_reach)) * 0.80
                    sim_matrix[i, j] = max(sim_matrix[i, j], proximity)

        return sim_matrix

    def _linear_assignment(
        self,
        tracks: List[SingleTrack],
        detections: List[Detection],
        threshold: float
    ) -> Tuple[List[Tuple[int, int]], List[int], List[int]]:
        """
        Greedy scale-aware similarity association between tracks and detections.
        """
        if len(tracks) == 0 or len(detections) == 0:
            return [], list(range(len(tracks))), list(range(len(detections)))

        sim_matrix = self._compute_similarity_matrix(tracks, detections)

        matched_tracks = []
        unmatched_tracks = set(range(len(tracks)))
        unmatched_dets = set(range(len(detections)))

        # Find maximum similarity matches iteratively
        while len(unmatched_tracks) > 0 and len(unmatched_dets) > 0:
            best_sim = -1.0
            best_t = -1
            best_d = -1

            for t_idx in unmatched_tracks:
                for d_idx in unmatched_dets:
                    # Same class preference
                    if tracks[t_idx].class_name != detections[d_idx].class_name:
                        continue
                    sim = sim_matrix[t_idx, d_idx]
                    if sim > best_sim:
                        best_sim = sim
                        best_t = t_idx
                        best_d = d_idx

            if best_sim >= threshold and best_t >= 0 and best_d >= 0:
                matched_tracks.append((best_t, best_d))
                unmatched_tracks.remove(best_t)
                unmatched_dets.remove(best_d)
            else:
                break

        return matched_tracks, sorted(list(unmatched_tracks)), sorted(list(unmatched_dets))
