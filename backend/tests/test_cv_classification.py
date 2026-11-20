"""Tests for Jersey color feature extraction and team classification."""
import pytest
import numpy as np

from app.cv_engine.classification.jersey_feature_extractor import JerseyFeatureExtractor
from app.cv_engine.classification.color_clustering import TeamColorClusterer
from app.cv_engine.classification.team_classifier import TeamClassifier
from app.cv_engine.tracking.tracker_interface import TrackedObject, TrackState


def test_jersey_crop_extraction():
    extractor = JerseyFeatureExtractor()
    # Dummy frame (480, 640, 3)
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    frame[100:300, 100:200] = (255, 0, 0)  # Blue box

    crop = extractor.extract_jersey_crop(frame, [100, 100, 200, 300])
    assert crop is not None
    assert crop.shape[0] > 0
    assert crop.shape[1] > 0


def test_team_color_clusterer():
    clusterer = TeamColorClusterer(min_cluster_distance=20.0)

    # 5 blue samples (Team A) and 5 red samples (Team B)
    blue_samples = [np.array([20.0 + i, 30.0, 220.0], dtype=np.float32) for i in range(5)]
    red_samples = [np.array([220.0 + i, 20.0, 30.0], dtype=np.float32) for i in range(5)]
    all_samples = blue_samples + red_samples

    fitted = clusterer.fit(all_samples)
    assert fitted is True
    assert clusterer.is_fitted is True

    # Predict new blue query
    team_blue, conf_blue = clusterer.predict(np.array([25.0, 32.0, 218.0], dtype=np.float32))
    # Predict new red query
    team_red, conf_red = clusterer.predict(np.array([215.0, 22.0, 35.0], dtype=np.float32))

    assert team_blue != team_red
    assert team_blue in ("team_a", "team_b")
    assert team_red in ("team_a", "team_b")


def test_team_classifier_referee_goalkeeper():
    classifier = TeamClassifier()
    dummy_frame = np.zeros((200, 200, 3), dtype=np.uint8)

    ref_track = TrackedObject(1, "referee", [10, 10, 40, 80], 0.9, 0, 0.0, TrackState.TRACKED)
    gk_track = TrackedObject(2, "goalkeeper", [50, 10, 80, 80], 0.9, 0, 0.0, TrackState.TRACKED)

    classifier.process_frame_tracks(dummy_frame, [ref_track, gk_track], frame_idx=0)
    assert ref_track.team == "referee"
    assert gk_track.team == "goalkeeper"
