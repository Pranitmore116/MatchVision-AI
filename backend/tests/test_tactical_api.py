"""
Integration tests for Tactical Intelligence REST APIs and CSV/JSON exports.
"""
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import get_db, Base, engine
from app.models.video import Video
from app.models.analysis_job import AnalysisJob
from app.models.pitch_calibration import PitchCalibration

client = TestClient(app)


@pytest.fixture
def mock_analysis_context():
    """Sets up a video and completed analysis job with synthetic frame results."""
    # Ensure tables exist
    Base.metadata.create_all(bind=engine)
    db = next(get_db())

    # Create dummy video
    vid = Video(
        id="test-vid-tactical-001",
        original_filename="sample_match.mp4",
        stored_filename="sample_match.mp4",
        file_size=1048576,
        status="analyzed",
    )
    db.merge(vid)

    # Create dummy analysis job
    job = AnalysisJob(
        id="test-job-tactical-001",
        video_id=vid.id,
        status="completed",
        progress=100.0,
        config={"metrics": {"processed_frames": 20, "average_fps": 25.0}},
    )
    db.merge(job)
    db.commit()

    # Synthetic CV results
    fake_results = {
        "metadata": {
            "video_filename": "sample_match.mp4",
            "video_fps": 25.0,
            "processed_frames": 20,
        },
        "frames": [
            {
                "frame_idx": 0,
                "timestamp": 0.0,
                "tracks": [
                    {"track_id": 1, "team": "Team A", "bottom_center": [100.0, 200.0], "confidence": 0.9},
                    {"track_id": 2, "team": "Team B", "bottom_center": [600.0, 400.0], "confidence": 0.85},
                ],
                "ball": {"x": 105.0, "y": 205.0, "confidence": 0.8, "is_detected": True, "closest_player_id": 1},
            },
            {
                "frame_idx": 1,
                "timestamp": 0.04,
                "tracks": [
                    {"track_id": 1, "team": "Team A", "bottom_center": [105.0, 202.0], "confidence": 0.92},
                    {"track_id": 2, "team": "Team B", "bottom_center": [595.0, 398.0], "confidence": 0.87},
                ],
                "ball": {"x": 108.0, "y": 204.0, "confidence": 0.85, "is_detected": True, "closest_player_id": 1},
            },
        ],
    }

    with patch("app.services.processing_service.processing_pipeline.get_results", return_value=fake_results):
        yield {"job_id": job.id, "video_id": vid.id}


def test_api_calibration_endpoints(mock_analysis_context):
    """Test GET and POST calibration endpoints."""
    job_id = mock_analysis_context["job_id"]

    # 1. Get initial uncalibrated state
    res = client.get(f"/api/analysis/{job_id}/calibration")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "uncalibrated"
    assert "reference_landmarks" in data

    # 2. Estimate calibration dry-run
    corrs = [
        {"image_point": [100, 100], "pitch_point": [0, 0]},
        {"image_point": [100, 500], "pitch_point": [0, 68]},
        {"image_point": [900, 100], "pitch_point": [105, 0]},
        {"image_point": [900, 500], "pitch_point": [105, 68]},
    ]
    res_est = client.post(f"/api/analysis/{job_id}/calibration/estimate", json={"correspondences": corrs})
    assert res_est.status_code == 200
    assert res_est.json()["success"] is True

    # 3. Save calibration
    res_save = client.post(
        f"/api/analysis/{job_id}/calibration",
        json={"correspondences": corrs, "pitch_length": 105.0, "pitch_width": 68.0},
    )
    assert res_save.status_code == 200
    assert res_save.json()["status"] == "calibrated"

    # 4. Verify calibrated status persisted
    res_cal = client.get(f"/api/analysis/{job_id}/calibration")
    assert res_cal.status_code == 200
    assert res_cal.json()["is_calibrated"] is True


def test_api_tactical_pitch_and_players(mock_analysis_context):
    """Test 2D tactical pitch snapshot and player analytics endpoints."""
    job_id = mock_analysis_context["job_id"]

    # Tactical pitch snapshot
    res_pitch = client.get(f"/api/analysis/{job_id}/pitch")
    assert res_pitch.status_code == 200
    pdata = res_pitch.json()
    assert len(pdata["players"]) == 2
    assert pdata["ball"] is not None

    # Players list
    res_players = client.get(f"/api/analysis/{job_id}/players")
    assert res_players.status_code == 200
    assert "1" in res_players.json()["players"]

    # Single player profile
    res_p1 = client.get(f"/api/analysis/{job_id}/players/1")
    assert res_p1.status_code == 200
    assert res_p1.json()["track_id"] == 1


def test_api_teams_formation_possession_insights(mock_analysis_context):
    """Test team analytics, formations, possession, and tactical insights endpoints."""
    job_id = mock_analysis_context["job_id"]

    # Teams
    res_teams = client.get(f"/api/analysis/{job_id}/teams")
    assert res_teams.status_code == 200
    assert "team_a" in res_teams.json()["teams"]

    # Formations
    res_form = client.get(f"/api/analysis/{job_id}/formation")
    assert res_form.status_code == 200
    assert "team_a" in res_form.json()

    # Possession
    res_poss = client.get(f"/api/analysis/{job_id}/possession")
    assert res_poss.status_code == 200
    assert "percentages" in res_poss.json()

    # Tactical Insights
    res_insights = client.get(f"/api/analysis/{job_id}/insights")
    assert res_insights.status_code == 200
    assert res_insights.json()["total_insights"] > 0


def test_api_export_endpoints(mock_analysis_context):
    """Test CSV and JSON export routes."""
    job_id = mock_analysis_context["job_id"]

    # Players CSV
    r_csv = client.get(f"/api/analysis/{job_id}/export/players.csv")
    assert r_csv.status_code == 200
    assert "Track ID,Team,Role" in r_csv.text

    # Teams CSV
    r_tcsv = client.get(f"/api/analysis/{job_id}/export/teams.csv")
    assert r_tcsv.status_code == 200
    assert "Team,Frames Tracked" in r_tcsv.text

    # Possession CSV
    r_pcsv = client.get(f"/api/analysis/{job_id}/export/possession.csv")
    assert r_pcsv.status_code == 200
    assert "Start Time" in r_pcsv.text

    # Summary JSON
    r_json = client.get(f"/api/analysis/{job_id}/export/summary.json")
    assert r_json.status_code == 200
    assert r_json.json()["job_id"] == job_id
