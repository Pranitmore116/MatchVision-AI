"""
Unit tests for football pitch geometry, landmarks, and homography perspective transformation.
"""
import pytest
import numpy as np

from app.tactical_engine.pitch.pitch_model import FootballPitch, default_pitch
from app.tactical_engine.pitch.homography import HomographyTransformer
from app.tactical_engine.pitch.calibration_manager import CalibrationManager


def test_pitch_geometry_and_landmarks():
    """Verify FIFA standard pitch dimensions, center spot, and landmarks."""
    pitch = FootballPitch(length=105.0, width=68.0)
    assert pitch.length == 105.0
    assert pitch.width == 68.0
    assert pitch.center_spot == (52.5, 34.0)

    landmarks = pitch.get_standard_landmarks()
    assert "corner_top_left" in landmarks
    assert landmarks["corner_top_left"]["x"] == 0.0
    assert landmarks["corner_top_left"]["y"] == 0.0

    assert "center_spot" in landmarks
    assert landmarks["center_spot"]["x"] == 52.5
    assert landmarks["center_spot"]["y"] == 34.0

    assert "penalty_area_top_left" in landmarks
    assert pitch.is_inside_pitch(50.0, 30.0) is True
    assert pitch.is_inside_pitch(-10.0, 30.0) is False


def test_homography_known_affine_transform():
    """Test planar homography calculation with known ground-truth affine correspondence."""
    transformer = HomographyTransformer(default_pitch)

    # 4 synthetic image points mapped to pitch corners
    image_points = [
        (100.0, 100.0),
        (100.0, 500.0),
        (900.0, 100.0),
        (900.0, 500.0),
    ]
    pitch_points = [
        (0.0, 0.0),
        (0.0, 68.0),
        (105.0, 0.0),
        (105.0, 68.0),
    ]

    result = transformer.estimate_homography(image_points, pitch_points)
    assert result["success"] is True
    assert result["status"] == "calibrated"
    assert result["reprojection_error"] < 0.1  # Negligible error on synthetic grid
    assert result["quality_score"] > 0.8

    H = result["homography_matrix"]
    assert len(H) == 9

    # Project image center (500, 300) should be exact pitch center (52.5, 34.0)
    X, Y, is_inside = transformer.image_to_pitch(500.0, 300.0, H)
    assert pytest.approx(X, abs=0.5) == 52.5
    assert pytest.approx(Y, abs=0.5) == 34.0
    assert is_inside is True

    # Test reverse projection pitch to image
    u, v = transformer.pitch_to_image(52.5, 34.0, H)
    assert pytest.approx(u, abs=0.5) == 500.0
    assert pytest.approx(v, abs=0.5) == 300.0


def test_homography_collinear_and_insufficient_points():
    """Verify rejection of collinear or insufficient correspondence sets."""
    transformer = HomographyTransformer(default_pitch)

    # Rejects fewer than 4 points
    res_few = transformer.estimate_homography([(10.0, 10.0), (20.0, 20.0)], [(0.0, 0.0), (10.0, 10.0)])
    assert res_few["success"] is False
    assert res_few["status"] == "insufficient_points"

    # Rejects collinear points
    collinear_img = [(10.0, 10.0), (20.0, 20.0), (30.0, 30.0), (40.0, 40.0)]
    pitch_pts = [(0.0, 0.0), (10.0, 0.0), (20.0, 0.0), (30.0, 0.0)]
    res_collinear = transformer.estimate_homography(collinear_img, pitch_pts)
    assert res_collinear["success"] is False
    assert res_collinear["status"] == "collinear_points"


def test_calibration_manager_and_automatic_fallback():
    """Verify calibration manager correspondence resolution and truthful auto-calibration disclaimer."""
    calib_mgr = CalibrationManager()
    ref_landmarks = calib_mgr.get_reference_landmarks()
    assert "center_spot" in ref_landmarks

    # Test automatic calibration entry point
    dummy_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    auto_res = calib_mgr.estimate_automatic_calibration(dummy_frame)
    assert auto_res["success"] is False
    assert auto_res["status"] == "model_weights_required"
    assert "SoccerNet" in auto_res["message"]
