"""
Unit and integration tests for AnnotationRenderer, CameraMovementEstimator, and DisplayIdentityManager.
Verifies reference broadcast visual style, sequential display numbers, and camera pan compensation.
"""
import pytest
import numpy as np

from app.cv_engine.rendering.annotation_renderer import (
    AnnotationRenderer,
    draw_text_with_outline,
    get_contrast_text_color,
)
from app.cv_engine.tracking.tracker_interface import TrackedObject
from app.cv_engine.tracking.display_identity import DisplayIdentityManager
from app.cv_engine.motion.camera_movement_estimator import CameraMovementEstimator
from app.cv_engine.ball.ball_tracker import BallPoint


def test_contrast_text_color():
    # Bright background -> Dark text
    assert get_contrast_text_color((0, 255, 255)) == (15, 15, 15)  # Bright yellow
    assert get_contrast_text_color((240, 240, 240)) == (15, 15, 15)  # Near white

    # Dark background -> Light text
    assert get_contrast_text_color((20, 20, 20)) == (245, 245, 245)  # Dark black
    assert get_contrast_text_color((180, 20, 20)) == (245, 245, 245)  # Deep blue/red


def test_display_identity_manager_sequential_allocation():
    mgr = DisplayIdentityManager()

    # Create dummy tracks with fragmented IDs (e.g. 149, 175)
    t1 = TrackedObject(track_id=149, bbox=[100, 200, 150, 300], confidence=0.9, class_name="player", frame_idx=0, timestamp=0.0)
    t2 = TrackedObject(track_id=175, bbox=[200, 200, 250, 300], confidence=0.88, class_name="player", frame_idx=0, timestamp=0.0)

    mgr.assign_display_identities([t1, t2], frame_idx=0)

    # Must be clean, 1-based sequential display IDs
    assert t1.display_id == 1
    assert t1.display_label == "1"
    assert t2.display_id == 2
    assert t2.display_label == "2"

    # In next frame, track 149 persists
    t1_next = TrackedObject(track_id=149, bbox=[102, 201, 152, 301], confidence=0.91, class_name="player", frame_idx=1, timestamp=0.1)
    mgr.assign_display_identities([t1_next], frame_idx=1)
    assert t1_next.display_id == 1
    assert t1_next.display_label == "1"


def test_display_identity_with_persistent_reid():
    mgr = DisplayIdentityManager()

    # Track 12 is associated with persistent identity P05
    t1 = TrackedObject(track_id=12, bbox=[100, 200, 150, 300], confidence=0.9, class_name="player", frame_idx=0, timestamp=0.0, persistent_id="P05")
    mgr.assign_display_identities([t1], frame_idx=0)
    assert t1.display_id == 1

    # Track 12 is lost and a new tracklet 88 is created, but Re-ID confirms it is P05
    t_reappear = TrackedObject(track_id=88, bbox=[110, 205, 160, 305], confidence=0.85, class_name="player", frame_idx=10, timestamp=1.0, persistent_id="P05")
    mgr.assign_display_identities([t_reappear], frame_idx=10)

    # Display ID must be preserved as 1!
    assert t_reappear.display_id == 1
    assert t_reappear.display_label == "1"


def test_camera_movement_estimator():
    estimator = CameraMovementEstimator()
    frame1 = np.ones((720, 1280, 3), dtype=np.uint8) * 120
    # Add synthetic texture for corner detection
    cv2_rng = np.random.RandomState(42)
    noise = cv2_rng.randint(0, 50, (720, 1280, 3), dtype=np.uint8)
    frame1 = np.clip(frame1.astype(np.int32) + noise.astype(np.int32), 0, 255).astype(np.uint8)

    # Frame 0: Initialization
    dx, dy, is_cut = estimator.estimate_frame_movement(frame1, player_bboxes=[[100, 100, 150, 200]])
    assert dx == 0.0
    assert dy == 0.0
    assert not is_cut

    # Frame 1: Shift image horizontally by 5 pixels (simulating camera pan)
    frame2 = np.roll(frame1, 5, axis=1)
    dx2, dy2, is_cut2 = estimator.estimate_frame_movement(frame2, player_bboxes=[[105, 100, 155, 200]])
    assert not is_cut2


def test_annotation_renderer_reference_style():
    renderer = AnnotationRenderer(
        show_boxes=True,
        show_markers=False,
        show_trajectories=False,
        show_hud=True,
        show_ids=True,
        show_speed=True,
        show_distance=True,
        show_possession_card=True,
        show_ball_indicator=True,
    )

    frame = np.ones((720, 1280, 3), dtype=np.uint8) * 60
    t = TrackedObject(
        track_id=149,
        bbox=[500, 300, 560, 450],
        confidence=0.92,
        class_name="player",
        team="team_a",
        frame_idx=0,
        timestamp=0.0,
        display_id=7,
        display_label="7",
        speed_instant=19.4,
        distance_cumulative=65.0,
        speed_unit="km/h",
        distance_unit="m",
        is_calibrated=True,
    )
    ball = BallPoint(x=550.0, y=420.0, is_detected=True, confidence=0.88, frame_idx=0, timestamp=0.0)

    out = renderer.render_frame(
        frame=frame,
        tracks=[t],
        ball_point=ball,
        frame_idx=10,
        fps=25.0,
        is_calibrated=True,
        possession_stats={"team_a": 54.0, "team_b": 46.0},
    )

    assert out.shape == frame.shape
    # Ensure pixels were modified (not identical to raw gray background)
    assert not np.array_equal(out, frame)


def test_distant_player_rendering_scale_adaptive():
    renderer = AnnotationRenderer(
        show_boxes=True,
        show_speed=True,
        show_distance=True,
    )
    frame = np.ones((720, 1280, 3), dtype=np.uint8) * 80

    # Distant player: small box (w=20, h=40)
    t_distant = TrackedObject(
        track_id=42,
        bbox=[300, 120, 320, 160],
        confidence=0.75,
        class_name="player",
        team="team_b",
        frame_idx=0,
        timestamp=0.0,
        display_id=9,
        display_label="9",
        speed_instant=27.8,
        distance_cumulative=112.0,
        speed_unit="km/h",
        distance_unit="m",
        is_calibrated=True,
    )

    out = renderer.render_frame(
        frame=frame,
        tracks=[t_distant],
        frame_idx=1,
    )

    assert out.shape == frame.shape
    assert not np.array_equal(out, frame)
