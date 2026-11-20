"""Tests for ByteTrack multi-object tracker."""
import pytest
from app.cv_engine.detection.detector_interface import Detection
from app.cv_engine.tracking.bytetrack_tracker import ByteTrackTracker
from app.cv_engine.tracking.tracker_interface import TrackState


def test_tracker_initialization():
    tracker = ByteTrackTracker()
    assert tracker.next_track_id == 1
    assert len(tracker.tracks) == 0


def test_track_creation_and_association():
    tracker = ByteTrackTracker(high_conf_thresh=0.5, match_thresh=0.5)

    # Frame 0: Single player detection
    d0 = [
        Detection(
            frame_idx=0,
            timestamp=0.0,
            bbox=[100.0, 100.0, 150.0, 200.0],
            confidence=0.85,
            class_id=0,
            class_name="player",
            model_id="yolov8n",
        )
    ]
    t0 = tracker.update(d0, frame_idx=0, timestamp=0.0)
    # On first frame, track is created (state is NEW, 1 hit)
    assert len(tracker.tracks) == 1
    track_id = tracker.tracks[0].track_id

    # Frame 1: Slightly moved player
    d1 = [
        Detection(
            frame_idx=1,
            timestamp=0.04,
            bbox=[102.0, 101.0, 152.0, 201.0],
            confidence=0.88,
            class_id=0,
            class_name="player",
            model_id="yolov8n",
        )
    ]
    active = tracker.update(d1, frame_idx=1, timestamp=0.04)
    # Track should be confirmed (TRACKED with >= 2 hits)
    assert len(active) == 1
    assert active[0].track_id == track_id
    assert active[0].state == TrackState.TRACKED
    assert len(active[0].history) == 2


def test_track_missed_and_recovery():
    tracker = ByteTrackTracker(max_lost_frames=5, max_coast_frames=1)

    # Frame 0: Spawn player
    d0 = [Detection(0, 0.0, [50, 50, 80, 120], 0.9, 0, "player", "m")]
    tracker.update(d0, 0, 0.0)

    # Frame 1: Confirm track
    d1 = [Detection(1, 0.04, [51, 51, 81, 121], 0.9, 0, "player", "m")]
    active1 = tracker.update(d1, 1, 0.04)
    assert len(active1) == 1
    tid = active1[0].track_id

    # Frame 2: Occlusion (1-frame miss coasted smoothly)
    active2 = tracker.update([], 2, 0.08)
    assert len(active2) == 1  # smoothly coasted so player does not miss a box!
    assert active2[0].track_id == tid

    # Frame 3: Continued occlusion (exceeds max_coast_frames=1)
    active3 = tracker.update([], 3, 0.12)
    assert len(active3) == 0  # now marked lost after grace window
    assert tracker.tracks[0].state == TrackState.LOST

    # Frame 4: Player reappears with low confidence (ByteTrack stage 2 association)
    d4 = [Detection(4, 0.16, [53, 53, 83, 123], 0.35, 0, "player", "m")]
    active4 = tracker.update(d4, 4, 0.16)
    assert len(active4) == 1
    assert active4[0].track_id == tid
    assert active4[0].state == TrackState.TRACKED


def test_distant_small_player_tracking_with_zero_iou():
    tracker = ByteTrackTracker()

    # Distant small player: w=20, h=40
    d0 = [Detection(0, 0.0, [200.0, 100.0, 220.0, 140.0], 0.80, 0, "player", "m")]
    tracker.update(d0, 0, 0.0)

    d1 = [Detection(1, 0.04, [202.0, 101.0, 222.0, 141.0], 0.82, 0, "player", "m")]
    active1 = tracker.update(d1, 1, 0.04)
    assert len(active1) == 1
    tid = active1[0].track_id

    # Frame 2: 18px jump due to camera pan in long-distance shot (IoU drops to ~0.0)
    d2 = [Detection(2, 0.08, [222.0, 103.0, 242.0, 143.0], 0.70, 0, "player", "m")]
    active2 = tracker.update(d2, 2, 0.08)

    # Must preserve identity via scale-aware center proximity instead of dropping or spawning duplicate ID!
    assert len(active2) == 1
    assert active2[0].track_id == tid
    assert active2[0].state == TrackState.TRACKED
