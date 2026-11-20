"""Tests for Ball detection and tracking."""
import pytest
from app.cv_engine.detection.detector_interface import Detection
from app.cv_engine.ball.ball_detector import BallDetector
from app.cv_engine.ball.ball_tracker import BallTracker
from app.cv_engine.tracking.tracker_interface import TrackedObject, TrackState


def test_ball_detector_filtering():
    detector = BallDetector(min_conf=0.20, min_dim=4, max_dim=50)

    # Valid ball candidate
    valid_d = Detection(0, 0.0, [100, 100, 116, 116], 0.75, 32, "ball", "m")
    # Aspect ratio too elongated (e.g. 10x80)
    invalid_aspect = Detection(0, 0.0, [100, 100, 110, 180], 0.80, 32, "ball", "m")
    # Non-ball class
    player_d = Detection(0, 0.0, [200, 200, 250, 320], 0.90, 0, "player", "m")
    # Confidence too low
    low_conf = Detection(0, 0.0, [100, 100, 115, 115], 0.10, 32, "ball", "m")

    best = detector.filter_ball_candidates([valid_d, invalid_aspect, player_d, low_conf])
    assert best is not None
    assert best == valid_d


def test_ball_tracker_trajectory_and_possession():
    tracker = BallTracker(max_missed_frames=5, possession_dist_thresh=50.0)

    # Nearby player
    player = TrackedObject(
        track_id=10,
        class_name="player",
        bbox=[90.0, 50.0, 120.0, 110.0],
        confidence=0.9,
        frame_idx=0,
        timestamp=0.0,
        state=TrackState.TRACKED,
    )

    # Frame 0: Ball detected near player feet (cx=108, cy=108)
    cand = Detection(0, 0.0, [100.0, 100.0, 116.0, 116.0], 0.8, 32, "ball", "m")
    p0 = tracker.update(cand, frame_idx=0, timestamp=0.0, active_players=[player])

    assert p0 is not None
    assert p0.is_detected is True
    assert p0.closest_player_id == 10

    # Frame 1: Ball missed (interpolation takes over)
    p1 = tracker.update(None, frame_idx=1, timestamp=0.04)
    assert p1 is not None
    assert p1.is_detected is False

    summary = tracker.get_summary()
    assert summary["total_tracked_points"] == 2
    assert summary["detected_points"] == 1
    assert summary["interpolated_points"] == 1


def test_ball_jump_gating_and_spatial_scoring():
    detector = BallDetector(min_conf=0.20)

    # Candidate 1: Close to previous position (cx=115, cy=108), conf=0.45
    near_candidate = Detection(1, 0.04, [107.0, 100.0, 123.0, 116.0], 0.45, 32, "ball", "m")
    # Candidate 2: Distant spectator / shoe artifact (cx=700, cy=600), conf=0.70
    distant_candidate = Detection(1, 0.04, [692.0, 592.0, 708.0, 608.0], 0.70, 32, "ball", "m")

    # With predicted_pos at (108, 108), spatial decay and jump gating MUST select the near candidate
    best = detector.filter_ball_candidates(
        [distant_candidate, near_candidate],
        predicted_pos=(108.0, 108.0),
    )
    assert best is not None
    assert best == near_candidate


def test_kalman_filter_continuity_and_trail():
    tracker = BallTracker(max_missed_frames=6, possession_dist_thresh=50.0)

    # Frame 0: (100, 100)
    c0 = Detection(0, 0.0, [92.0, 92.0, 108.0, 108.0], 0.85, 32, "ball", "m")
    tracker.update(c0, frame_idx=0, timestamp=0.0)

    # Frame 1: ball moved right to (120, 100) (vx ~ 20 px/frame)
    c1 = Detection(1, 0.04, [112.0, 92.0, 128.0, 108.0], 0.88, 32, "ball", "m")
    tracker.update(c1, frame_idx=1, timestamp=0.04)

    # Predicted position for frame 2 should be projected forward in x direction
    pred = tracker.get_predicted_position()
    assert pred is not None
    assert pred[0] > 120.0  # Predicted forward movement

    # Frame 2: Occluded (None) - Kalman filter takes over
    p2 = tracker.update(None, frame_idx=2, timestamp=0.08)
    assert p2 is not None
    assert p2.is_detected is False
    assert p2.x > 120.0  # Kept moving along trajectory

    # Trajectory buffer contains all 3 points
    traj = tracker.get_recent_trajectory(10)
    assert len(traj) == 3
    assert traj[0]["is_detected"] is True
    assert traj[1]["is_detected"] is True
    assert traj[2]["is_detected"] is False

    pos_list = tracker.get_recent_positions(10)
    assert len(pos_list) == 3
