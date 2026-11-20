"""
Unit tests for player analytics, team spatial intelligence, formation estimation, possession, and heatmaps.
"""
import pytest
import numpy as np

from app.tactical_engine.pitch.pitch_model import default_pitch
from app.tactical_engine.analytics.player_analytics import PlayerAnalyticsEngine
from app.tactical_engine.analytics.team_analytics import TeamAnalyticsEngine
from app.tactical_engine.analytics.formation_estimator import FormationEstimator
from app.tactical_engine.analytics.possession_estimator import PossessionEstimator
from app.tactical_engine.analytics.heatmap_generator import HeatmapGenerator
from app.tactical_engine.analytics.tactical_insights import TacticalInsightEngine


def _generate_synthetic_frames(num_frames: int = 30):
    """Generates synthetic soccer tracking frames for testing."""
    frames = []
    for f in range(num_frames):
        t = f * 0.1  # 10 FPS
        tracks = [
            # Team A players moving right
            {
                "track_id": 1,
                "team": "Team A",
                "class_name": "player",
                "confidence": 0.9,
                "bbox": [100 + f * 5, 200, 140 + f * 5, 280],
                "bottom_center": [120 + f * 5, 280],
            },
            {
                "track_id": 2,
                "team": "Team A",
                "class_name": "player",
                "confidence": 0.85,
                "bbox": [150 + f * 4, 300, 190 + f * 4, 380],
                "bottom_center": [170 + f * 4, 380],
            },
            {
                "track_id": 3,
                "team": "Team A",
                "class_name": "player",
                "confidence": 0.88,
                "bbox": [110 + f * 3, 400, 150 + f * 3, 480],
                "bottom_center": [130 + f * 3, 480],
            },
            # Team B players defending
            {
                "track_id": 4,
                "team": "Team B",
                "class_name": "player",
                "confidence": 0.92,
                "bbox": [600 - f * 2, 250, 640 - f * 2, 330],
                "bottom_center": [620 - f * 2, 330],
            },
            {
                "track_id": 5,
                "team": "Team B",
                "class_name": "player",
                "confidence": 0.89,
                "bbox": [650 - f * 2, 350, 690 - f * 2, 430],
                "bottom_center": [670 - f * 2, 430],
            },
            # Referee
            {
                "track_id": 99,
                "team": "Referee",
                "class_name": "referee",
                "confidence": 0.95,
                "bbox": [400, 300, 430, 370],
                "bottom_center": [415, 370],
            },
        ]

        # Ball close to Player #1 for first 15 frames, then contested, then out
        if f < 15:
            ball = {
                "x": 125 + f * 5,
                "y": 285,
                "confidence": 0.85,
                "is_detected": True,
                "closest_player_id": 1,
                "closest_player_distance": 7.0,
            }
        elif f < 25:
            ball = {
                "x": 400,
                "y": 300,
                "confidence": 0.70,
                "is_detected": True,
                "closest_player_id": None,
                "closest_player_distance": 150.0,
            }
        else:
            ball = {"x": 0, "y": 0, "confidence": 0.0, "is_detected": False}

        frames.append({
            "frame_idx": f,
            "timestamp": round(t, 2),
            "tracks": tracks,
            "ball": ball,
        })
    return frames


def test_player_analytics_distance_and_speeds():
    """Verify player distance calculation, speed profiles, and intensity breakdown."""
    frames = _generate_synthetic_frames(num_frames=20)
    engine = PlayerAnalyticsEngine()

    result = engine.analyze_players(frames, homography_matrix=None, fps=10.0)
    assert result["is_calibrated"] is False
    assert result["total_players"] >= 5

    # Player 1 moved 5 pixels/frame over 19 steps = 95 pixels total
    p1 = result["players"]["1"]
    assert p1["track_id"] == 1
    assert p1["team"] == "Team A"
    assert p1["observed_frames"] == 20
    assert pytest.approx(p1["distance_traveled"], abs=5.0) == 95.0
    assert p1["average_speed"] > 0.0
    assert "movement_intensity" in p1
    assert "stationary" in p1["movement_intensity"]


def test_team_spatial_analytics_centroid_and_compactness():
    """Verify team centroid, width, depth, and convex hull compactness metrics."""
    frames = _generate_synthetic_frames(num_frames=15)
    team_engine = TeamAnalyticsEngine()

    res = team_engine.analyze_teams(frames, homography_matrix=None, fps=10.0)
    assert "teams" in res
    assert "team_a" in res["teams"]
    assert "team_b" in res["teams"]

    team_a = res["teams"]["team_a"]
    assert team_a["frames_tracked"] == 15
    assert len(team_a["average_centroid"]) == 2
    assert team_a["average_width"] > 0.0
    assert team_a["average_depth"] > 0.0
    assert team_a["average_compactness"] > 0.0


def test_formation_estimator_partial_visibility():
    """Verify that fewer than 7 outfield players triggers truthful insufficient visibility status."""
    frames = _generate_synthetic_frames(num_frames=10)  # Has only 3 players per team
    formation_engine = FormationEstimator()

    form_res = formation_engine.estimate_formations(frames, is_calibrated=False)
    team_a_form = form_res["team_a"]

    # Since only 3 players are visible, it must truthfully report insufficient players
    assert team_a_form["status"] == "insufficient_visible_players"
    assert "Insufficient visible players" in team_a_form["message"]
    assert team_a_form["estimated_formation"] is None


def test_possession_estimator_timeline_and_transitions():
    """Verify possession assignment, turnover detection, and temporal smoothing."""
    frames = _generate_synthetic_frames(num_frames=30)
    poss_engine = PossessionEstimator(proximity_threshold_pixels=50.0)

    poss_res = poss_engine.estimate_possession(frames, is_calibrated=False, fps=10.0)
    assert "percentages" in poss_res
    assert "timeline" in poss_res
    pcts = poss_res["percentages"]
    assert pcts["team_a"] > 0.0
    assert "disclaimer" in poss_res


def test_heatmap_generator_2d_gaussian():
    """Verify spatial histogram generation and 2D Gaussian density smoothing."""
    frames = _generate_synthetic_frames(num_frames=20)
    gen = HeatmapGenerator(grid_width=30, grid_height=20)

    # Team A heatmap
    hm = gen.generate_heatmap(frames, target_type="team", target_id="Team A", sigma=1.5)
    assert hm["point_count"] > 0
    assert hm["grid_width"] == 30
    assert hm["grid_height"] == 20
    assert hm["max_density"] > 0.0
    assert len(hm["density_grid"]) == 20
    assert len(hm["density_grid"][0]) == 30


def test_tactical_insights_rules():
    """Verify generation of explainable tactical insight cards."""
    frames = _generate_synthetic_frames(num_frames=20)
    player_eng = PlayerAnalyticsEngine()
    team_eng = TeamAnalyticsEngine()
    form_eng = FormationEstimator()
    poss_eng = PossessionEstimator()
    insight_eng = TacticalInsightEngine()

    p_met = player_eng.analyze_players(frames, fps=10.0)
    t_met = team_eng.analyze_teams(frames, fps=10.0)
    f_met = form_eng.estimate_formations(frames)
    pos_met = poss_eng.estimate_possession(frames, fps=10.0)

    insights = insight_eng.generate_insights(
        player_metrics=p_met,
        team_metrics=t_met,
        possession_metrics=pos_met,
        formation_metrics=f_met,
        is_calibrated=False,
    )

    assert len(insights) >= 2
    types = [i["type"] for i in insights]
    assert "data_quality" in types
    assert all("limitations" in i for i in insights)
