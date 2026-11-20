"""
Unit and integration tests for dataset loaders, validators, and annotation converters.
"""
import pytest
from pathlib import Path

from app.datasets.soccernet_tracking_loader import SoccerNetTrackingLoader
from app.datasets.soccernet_calibration_loader import SoccerNetCalibrationLoader
from app.datasets.infactory_ball_loader import InfactoryBallLoader
from app.datasets.dataset_validator import DatasetValidator
from app.datasets.annotation_converter import AnnotationConverter
from app.cv_engine.evaluation.detection_metrics import DetectionMetricsCalculator

SAMPLES_DIR = Path(__file__).resolve().parent.parent.parent / "datasets" / "samples"


def test_soccernet_tracking_json_loader():
    """Verify loading SoccerNet tracking sequence in JSON format."""
    json_path = SAMPLES_DIR / "soccernet_tracking_sample.json"
    loader = SoccerNetTrackingLoader()
    data = loader.load_sequence_json(json_path)

    assert data["sequence"] == "SNMOT-060-SAMPLE"
    assert data["total_frames"] == 2
    assert data["unique_tracks"] == 6
    assert "player" in data["categories"]
    assert "ball" in data["categories"]
    assert "goalkeeper" in data["categories"]
    assert "referee" in data["categories"]

    # Verify frame 0 objects
    gt_frame_0 = loader.get_frame_ground_truth(data, frame_idx=0)
    assert len(gt_frame_0) == 6
    assert gt_frame_0[0]["class_name"] == "player"


def test_soccernet_tracking_mot_loader():
    """Verify loading SoccerNet tracking in MOTChallenge format (gt.txt)."""
    mot_path = SAMPLES_DIR / "gt_sample_mot.txt"
    loader = SoccerNetTrackingLoader()
    data = loader.load_mot_gt_txt(mot_path)

    assert data["total_annotations"] == 12
    assert data["unique_tracks"] == 6
    assert 1 in data["frames"]
    assert 2 in data["frames"]


def test_soccernet_calibration_loader():
    """Verify loading SoccerNet pitch keypoints and line annotations."""
    calib_path = SAMPLES_DIR / "soccernet_calibration_sample.json"
    loader = SoccerNetCalibrationLoader()
    calib = loader.load_calibration_json(calib_path)

    assert calib["total_keypoints"] == 8
    assert calib["valid_pitch_keypoints"] == 8
    assert len(calib["lines"]) == 3
    assert calib["homography_matrix"] is not None
    assert len(calib["homography_matrix"]) == 9

    # Verify conversion to API payload format
    payload = loader.convert_to_calibration_payload(calib)
    assert len(payload["correspondences"]) == 8
    assert payload["pitch_length"] == 105.0


def test_infactory_ball_loader():
    """Verify loading Infactory AI ball tracking JSON and YOLO txt formats."""
    ball_json_path = SAMPLES_DIR / "infactory_ball_sample.json"
    loader = InfactoryBallLoader()
    data = loader.load_json(ball_json_path)

    assert data["total_frames"] == 4
    assert data["detected_balls_count"] == 3
    assert data["occluded_balls_count"] == 1
    assert data["detection_rate"] == 0.75

    # Test YOLO txt parsing
    yolo_txt_path = SAMPLES_DIR / "infactory_ball_yolo_sample.txt"
    yolo_pt = loader.load_yolo_txt(yolo_txt_path, img_w=1920, img_h=1080, frame_idx=0)
    assert yolo_pt is not None
    assert yolo_pt.is_detected is True
    assert pytest.approx(yolo_pt.center[0], abs=2.0) == 599.0


def test_dataset_validator():
    """Verify dataset validation checks and error catching."""
    loader_track = SoccerNetTrackingLoader()
    track_data = loader_track.load_sequence_json(SAMPLES_DIR / "soccernet_tracking_sample.json")
    report_track = DatasetValidator.validate_tracking_data(track_data)
    assert report_track["is_valid"] is True
    assert report_track["status"] == "VALID"

    loader_calib = SoccerNetCalibrationLoader()
    calib_data = loader_calib.load_calibration_json(SAMPLES_DIR / "soccernet_calibration_sample.json")
    report_calib = DatasetValidator.validate_calibration_data(calib_data)
    assert report_calib["is_valid"] is True

    loader_ball = InfactoryBallLoader()
    ball_data = loader_ball.load_json(SAMPLES_DIR / "infactory_ball_sample.json")
    report_ball = DatasetValidator.validate_ball_data(ball_data)
    assert report_ball["is_valid"] is True


def test_annotation_converter_coco_and_yolo():
    """Verify conversion of SoccerNet Tracking into standard COCO and YOLO formats."""
    loader = SoccerNetTrackingLoader()
    seq_data = loader.load_sequence_json(SAMPLES_DIR / "soccernet_tracking_sample.json")

    # COCO conversion
    coco = AnnotationConverter.soccernet_to_coco(seq_data)
    assert "images" in coco
    assert "annotations" in coco
    assert len(coco["images"]) == 2
    assert len(coco["annotations"]) == 12

    # YOLO txt line conversion
    yolo_lines = AnnotationConverter.soccernet_to_yolo_txt_lines(seq_data["frames"][0])
    assert len(yolo_lines) == 6
    assert yolo_lines[0].startswith("0 ")  # class 0 (player)


def test_integration_with_detection_evaluation():
    """Verify running real detection evaluation against ground-truth SoccerNet annotations."""
    loader = SoccerNetTrackingLoader()
    seq_data = loader.load_sequence_json(SAMPLES_DIR / "soccernet_tracking_sample.json")
    gt_frame_0 = loader.get_frame_ground_truth(seq_data, frame_idx=0)

    # Simulated predictions with slight IoU shift
    preds = [
        {"bbox": [422.0, 312.0, 485.0, 450.0], "class_name": "player", "confidence": 0.95},
        {"bbox": [582.0, 342.0, 640.0, 475.0], "class_name": "player", "confidence": 0.91},
        {"bbox": [152.0, 382.0, 220.0, 530.0], "class_name": "goalkeeper", "confidence": 0.88},
        {"bbox": [591.0, 461.0, 608.0, 478.0], "class_name": "ball", "confidence": 0.92},
    ]

    eval_result = DetectionMetricsCalculator.evaluate_predictions(preds, gt_frame_0, iou_threshold=0.50)
    assert eval_result["overall_precision"] > 0.0
    assert eval_result["overall_recall"] > 0.0
    assert "player" in eval_result["class_breakdown"]
    assert "ball" in eval_result["class_breakdown"]
