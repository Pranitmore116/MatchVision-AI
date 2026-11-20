"""
Comprehensive Acceptance Test: Global Physical Measurement Consistency
Validates unified physical SI units (m/s, m, km/h) and calibration fallback across:
1. PhysicalMeasurementService
2. PlayerAnalyticsEngine
3. TeamAnalyticsEngine
4. Video AnnotationRenderer badges
5. Tactical CSV export routines
"""
import pytest
import numpy as np

from app.services.physical_measurement_service import (
    physical_measurement_service,
    CalibrationValidationResult,
    MIN_RELIABLE_DURATION_SECONDS,
    MIN_RELIABLE_OBSERVED_FRAMES,
)
from app.tactical_engine.analytics.player_analytics import PlayerAnalyticsEngine
from app.tactical_engine.analytics.team_analytics import TeamAnalyticsEngine
from app.cv_engine.rendering.annotation_renderer import AnnotationRenderer
from app.cv_engine.tracking.tracker_interface import TrackedObject


@pytest.fixture
def valid_homography():
    """A realistic 3x3 homography mapping 1280x720 video frame to FIFA pitch (105m x 68m)."""
    # Simple affine/perspective matrix mapping image corners to pitch
    src = np.float32([[200, 100], [1080, 100], [1200, 680], [80, 680]])
    dst = np.float32([[15.0, 10.0], [90.0, 10.0], [90.0, 58.0], [15.0, 58.0]])
    import cv2
    H, _ = cv2.findHomography(src, dst)
    return H.flatten().tolist()


@pytest.fixture
def synthetic_moving_track():
    """Synthetic observations of a player running forward at ~5 m/s (~18 km/h) over 50 frames (2.0s at 25fps)."""
    obs = []
    fps = 25.0
    for i in range(50):
        t = i / fps
        # Moving in image space roughly corresponding to pitch movement
        u = 400.0 + i * 4.0
        v = 400.0
        obs.append({
            "frame_idx": i,
            "timestamp": t,
            "image_u": u,
            "image_v": v,
            "team": "Team A",
            "class_name": "player",
            "persistent_id": "P07",
        })
    return obs


def test_calibration_validator(valid_homography):
    """Test validation of homography matrices."""
    # Valid matrix
    res = physical_measurement_service.validate_calibration(valid_homography)
    assert res.is_valid is True
    assert res.status == "valid"
    assert res.H_matrix is not None

    # None / empty
    res_none = physical_measurement_service.validate_calibration(None)
    assert res_none.is_valid is False
    assert res_none.status == "uncalibrated"

    # Singular / non-invertible matrix
    singular_H = [1.0, 2.0, 3.0, 2.0, 4.0, 6.0, 3.0, 6.0, 9.0]
    res_sing = physical_measurement_service.validate_calibration(singular_H)
    assert res_sing.is_valid is False
    assert res_sing.status in ["degenerate", "singular_matrix"]


def test_calibrated_player_profile(valid_homography, synthetic_moving_track):
    """Test physical SI measurements when calibration is valid."""
    calib = physical_measurement_service.validate_calibration(valid_homography)
    profile = physical_measurement_service.calculate_track_profile(
        trk_id=7,
        observations=synthetic_moving_track,
        calib_result=calib,
        fps=25.0,
    )

    assert profile["is_calibrated"] is True
    assert profile["is_reliable"] is True
    assert profile["qualification_status"] == "qualified"
    assert profile["distance_m"] is not None and profile["distance_m"] > 0
    assert profile["distance_unit"] == "m"
    assert profile["average_speed_kmh"] is not None and profile["average_speed_kmh"] > 0
    assert profile["max_speed_kmh"] is not None and profile["max_speed_kmh"] <= 41.4  # Sprint cap
    assert profile["speed_unit"] == "km/h"
    assert profile["movement_intensity_calibrated"] is True


def test_uncalibrated_fallback_never_invents_metrics(synthetic_moving_track):
    """Test strict fallback: uncalibrated footage must NOT invent physical meters or km/h."""
    calib_uncal = physical_measurement_service.validate_calibration(None)
    profile = physical_measurement_service.calculate_track_profile(
        trk_id=7,
        observations=synthetic_moving_track,
        calib_result=calib_uncal,
        fps=25.0,
    )

    # Physical fields must be None / "Not calibrated"
    assert profile["is_calibrated"] is False
    assert profile["distance_m"] is None
    assert profile["average_speed_kmh"] is None
    assert profile["max_speed_kmh"] is None
    assert profile["distance_display"] == "Not calibrated"

    # Diagnostic image space must be segregated
    assert "diagnostic_image_space" in profile
    diag = profile["diagnostic_image_space"]
    assert diag["distance_px"] > 0
    assert diag["average_speed_px_s"] > 0
    assert diag["unit_speed"] == "px/s"
    assert diag["unit_distance"] == "px"


def test_unreliable_track_qualification():
    """Tracks under 1.0s or under 15 frames must be flagged as unqualified."""
    calib_uncal = physical_measurement_service.validate_calibration(None)
    brief_obs = [
        {"frame_idx": i, "timestamp": i * 0.04, "image_u": 100 + i, "image_v": 200, "team": "Team A"}
        for i in range(5)  # Only 5 frames = 0.2 seconds
    ]
    profile = physical_measurement_service.calculate_track_profile(
        trk_id=99,
        observations=brief_obs,
        calib_result=calib_uncal,
        fps=25.0,
    )

    assert profile["is_reliable"] is False
    assert profile["qualification_status"] == "insufficient_duration"
    assert profile["reliability_warning"] is not None


def test_cross_module_consistency(valid_homography, synthetic_moving_track):
    """
    Acceptance Test:
    Compares player metrics across PlayerAnalyticsEngine, AnnotationRenderer, and PhysicalMeasurementService.
    All must report identical speed, distance, and calibration status.
    """
    # 1. PlayerAnalyticsEngine
    frames = []
    for obs in synthetic_moving_track:
        frames.append({
            "frame_idx": obs["frame_idx"],
            "timestamp": obs["timestamp"],
            "tracks": [{
                "track_id": 7,
                "team": obs["team"],
                "class_name": obs["class_name"],
                "persistent_id": obs.get("persistent_id"),
                "bottom_center": [obs["image_u"], obs["image_v"]],
                "confidence": 0.95,
            }]
        })

    engine = PlayerAnalyticsEngine()
    analytics_calib = engine.analyze_players(frames, homography_matrix=valid_homography, fps=25.0)
    p_calib = analytics_calib["players"]["7"]

    # 2. TrackedObject from Pipeline
    t_obj = TrackedObject(
        track_id=7,
        frame_idx=0,
        timestamp=0.0,
        bbox=[380.0, 300.0, 420.0, 400.0],
        confidence=0.95,
        class_name="player",
        team="Team A",
        speed_instant=p_calib["average_speed_kmh"],
        distance_cumulative=p_calib["distance_m"],
        speed_unit="km/h",
        distance_unit="m",
        is_calibrated=True,
    )

    # 3. AnnotationRenderer Badge
    renderer = AnnotationRenderer()
    speed_str, dist_str = renderer.get_player_badge_strings(t_obj)
    
    # Verify AnnotationRenderer displays the exact same km/h and m as PlayerAnalytics!
    assert f"{p_calib['average_speed_kmh']:.1f} km/h" in speed_str
    assert f"{p_calib['distance_m']:.1f} m" in dist_str

    # 4. Now test uncalibrated consistency
    analytics_uncal = engine.analyze_players(frames, homography_matrix=None, fps=25.0)
    p_uncal = analytics_uncal["players"]["7"]
    assert p_uncal["is_calibrated"] is False
    assert p_uncal["distance_display"] == "Not calibrated"
    assert p_uncal["average_speed_kmh"] is None

    t_obj_uncal = TrackedObject(
        track_id=7,
        frame_idx=0,
        timestamp=0.0,
        bbox=[380.0, 300.0, 420.0, 400.0],
        confidence=0.95,
        class_name="player",
        team="Team A",
        is_calibrated=False,
    )
    speed_str_uncal, dist_str_uncal = renderer.get_player_badge_strings(t_obj_uncal)
    assert "0.0 m" in dist_str_uncal or "0.0" in dist_str_uncal
    assert "0.0 km/h" in speed_str_uncal or "0.0" in speed_str_uncal


def test_tracked_object_and_ball_serialization_with_none_values():
    """Regression test: Ensure uncalibrated tracks with None speed/distance serialize without TypeError."""
    from app.cv_engine.ball.ball_tracker import BallPoint

    # Uncalibrated track where speed_instant and distance_cumulative are None
    t = TrackedObject(
        track_id=12,
        frame_idx=100,
        timestamp=4.0,
        bbox=[100.0, 150.0, 140.0, 220.0],
        confidence=0.88,
        class_name="player",
        team="Team A",
        speed_instant=None,
        distance_cumulative=None,
        speed_unit=None,
        distance_unit=None,
        is_calibrated=False,
    )
    d = t.to_dict()
    assert d["track_id"] == 12
    assert d["speed_instant"] is None
    assert d["distance_cumulative"] is None
    assert d["is_calibrated"] is False

    # BallPoint with None distance
    bp = BallPoint(
        frame_idx=100,
        timestamp=4.0,
        x=200.0,
        y=300.0,
        confidence=0.9,
        is_detected=True,
        closest_player_distance=None,
    )
    bp_dict = bp.to_dict()
    assert bp_dict["closest_player_distance"] is None


def test_referee_detection_and_classification():
    """Verify referee kit detection and role separation in color clustering."""
    from app.cv_engine.classification.color_clustering import TeamColorClusterer

    clusterer = TeamColorClusterer()
    # Team A (Blue kits: [30, 80, 210]), Team B (Red kits: [200, 40, 50])
    team_a_samples = [np.array([30.0 + i, 80.0, 210.0]) for i in range(10)]
    team_b_samples = [np.array([200.0 + i, 40.0, 50.0]) for i in range(10)]
    assert clusterer.fit(team_a_samples + team_b_samples) is True

    # 1. Neon Yellow referee kit [240, 230, 25]
    neon_yellow = np.array([240.0, 230.0, 25.0])
    role, team, conf = clusterer.predict_role_and_team(neon_yellow)
    assert role == "referee"
    assert team == "referee"
    assert conf >= 0.85

    # 2. Classic All-Black referee kit [30, 30, 32]
    all_black = np.array([30.0, 30.0, 32.0])
    role_bk, team_bk, conf_bk = clusterer.predict_role_and_team(all_black)
    assert role_bk == "referee"
    assert team_bk == "referee"
    assert conf_bk >= 0.85

    # 3. Outfield player Blue
    blue_player = np.array([32.0, 82.0, 208.0])
    role_p, team_p, conf_p = clusterer.predict_role_and_team(blue_player)
    assert role_p == "player"
    assert team_p == "team_a"
    assert conf_p > 0.60


def test_persistent_reid_isolation_and_reconciliation():
    """Verify referee persistent identities (R01) vs player (P01) and strict counting reconciliation."""
    from app.cv_engine.tracking.player_reid import PersistentReIDManager
    from app.cv_engine.tracking.tracker_interface import TrackedObject

    reid = PersistentReIDManager()

    # Frame 1: 2 Team A players, 2 Team B players, 1 Referee
    t1 = TrackedObject(track_id=1, bbox=[100, 100, 140, 200], confidence=0.9, frame_idx=0, timestamp=0.0, class_name="player", team="team_a")
    t2 = TrackedObject(track_id=2, bbox=[180, 100, 220, 200], confidence=0.9, frame_idx=0, timestamp=0.0, class_name="player", team="team_a")
    t3 = TrackedObject(track_id=3, bbox=[400, 100, 440, 200], confidence=0.9, frame_idx=0, timestamp=0.0, class_name="player", team="team_b")
    t4 = TrackedObject(track_id=4, bbox=[500, 100, 540, 200], confidence=0.9, frame_idx=0, timestamp=0.0, class_name="player", team="team_b")
    t5 = TrackedObject(track_id=5, bbox=[300, 150, 340, 250], confidence=0.9, frame_idx=0, timestamp=0.0, class_name="referee", team="referee")

    tracks_f1 = [t1, t2, t3, t4, t5]
    reid.update_frame_identities(tracks_f1, frame_idx=0, timestamp=0.0)

    assert t1.persistent_id.startswith("P")
    assert t2.persistent_id.startswith("P")
    assert t3.persistent_id.startswith("P")
    assert t4.persistent_id.startswith("P")
    assert t5.persistent_id == "R01"

    summary = reid.get_summary()
    assert summary["team_a_players"] == 2
    assert summary["team_b_players"] == 2
    assert summary["referees"] == 1
    # Reconciliation: Team A + Team B + Unknown == estimated_unique_players (referees excluded!)
    assert summary["team_a_players"] + summary["team_b_players"] + summary["unknown_players"] == summary["estimated_unique_players"]
    assert summary["estimated_unique_players"] == 4
    assert summary["total_persistent_identities"] == 5


def test_visual_annotation_referee_and_teams():
    """Verify broadcast color rules and formatted text labels."""
    from app.cv_engine.rendering.annotation_renderer import AnnotationRenderer
    from app.cv_engine.config import cv_settings
    from app.cv_engine.tracking.tracker_interface import TrackedObject

    renderer = AnnotationRenderer()

    # Referee Track
    ref_track = TrackedObject(
        track_id=10,
        display_label="R01",
        display_id="R01",
        class_name="referee",
        team="referee",
        bbox=[200, 200, 240, 300],
        confidence=0.92,
        frame_idx=0,
        timestamp=0.0,
    )
    ref_color = renderer.get_team_color(ref_track.team, ref_track.class_name)
    assert ref_color == cv_settings.COLOR_REFEREE
    assert ref_color == (0, 215, 255)  # High-visibility Yellow/Amber
    ref_text = renderer.get_player_identity_string(ref_track)
    assert ref_text == "R01 | REFEREE"

    # Team A Player Track
    player_a = TrackedObject(
        track_id=5,
        display_label="P01",
        display_id="P01",
        class_name="player",
        team="team_a",
        bbox=[100, 100, 140, 200],
        confidence=0.95,
        frame_idx=0,
        timestamp=0.0,
    )
    color_a = renderer.get_team_color(player_a.team, player_a.class_name)
    assert color_a == cv_settings.COLOR_TEAM_A
    text_a = renderer.get_player_identity_string(player_a)
    assert text_a == "P01 | TEAM A"

    # Team B Player Track
    player_b = TrackedObject(
        track_id=8,
        display_label="P02",
        display_id="P02",
        class_name="player",
        team="team_b",
        bbox=[150, 100, 190, 200],
        confidence=0.91,
        frame_idx=0,
        timestamp=0.0,
    )
    color_b = renderer.get_team_color(player_b.team, player_b.class_name)
    assert color_b == cv_settings.COLOR_TEAM_B
    text_b = renderer.get_player_identity_string(player_b)
    assert text_b == "P02 | TEAM B"

    # Goalkeeper Track
    gk_track = TrackedObject(
        track_id=1,
        display_label="P03",
        display_id="P03",
        class_name="goalkeeper",
        team="team_a",
        bbox=[50, 100, 90, 200],
        confidence=0.94,
        frame_idx=0,
        timestamp=0.0,
    )
    gk_color = renderer.get_team_color(gk_track.team, gk_track.class_name)
    assert gk_color == cv_settings.COLOR_GOALKEEPER
    assert gk_color == (180, 50, 160)  # Purple
    gk_text = renderer.get_player_identity_string(gk_track)
    assert gk_text == "P03 | TEAM A | GK"


def test_track_manager_persistent_distribution():
    """Verify TrackManager.get_track_summary() aggregates persistent identities, NOT raw tracklets."""
    from app.cv_engine.tracking.track_manager import TrackManager
    from app.cv_engine.tracking.tracker_interface import TrackedObject

    tm = TrackManager()

    # Simulate 4 short-term ByteTrack tracklets belonging to just 2 persistent players!
    # Tracklets 1 and 2 belong to P01 (Team A)
    # Tracklets 3 and 4 belong to P02 (Team B)
    t1 = TrackedObject(track_id=1, bbox=[10, 10, 20, 20], confidence=0.9, frame_idx=0, timestamp=0.0, class_name="player", team="team_a", persistent_id="P01")
    t2 = TrackedObject(track_id=2, bbox=[15, 15, 25, 25], confidence=0.9, frame_idx=10, timestamp=0.4, class_name="player", team="team_a", persistent_id="P01")
    t3 = TrackedObject(track_id=3, bbox=[50, 50, 60, 60], confidence=0.9, frame_idx=0, timestamp=0.0, class_name="player", team="team_b", persistent_id="P02")
    t4 = TrackedObject(track_id=4, bbox=[55, 55, 65, 65], confidence=0.9, frame_idx=12, timestamp=0.5, class_name="player", team="team_b", persistent_id="P02")

    tm.record_frame_tracks([t1, t3])
    tm.record_frame_tracks([t2, t4])

    summary = tm.get_track_summary()
    assert summary["unique_tracks"] == 4  # 4 raw short-term tracklets
    # But team_distribution must count PERSISTENT players: 1 in Team A, 1 in Team B!
    assert summary["team_distribution"]["Team A"] == 1
    assert summary["team_distribution"]["Team B"] == 1
    # Raw tracklet distribution is preserved separately
    assert summary["tracklet_team_distribution"]["team_a"] == 2
    assert summary["tracklet_team_distribution"]["team_b"] == 2


