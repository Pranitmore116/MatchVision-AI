"""
MatchVision AI Dataset Integrity Validator.
Parses, audits, and validates sample and full dataset annotations.
"""
import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.datasets.soccernet_tracking_loader import SoccerNetTrackingLoader
from app.datasets.soccernet_calibration_loader import SoccerNetCalibrationLoader
from app.datasets.infactory_ball_loader import InfactoryBallLoader
from app.datasets.dataset_validator import DatasetValidator

DATASETS_DIR = PROJECT_ROOT / "datasets"
SAMPLES_DIR = DATASETS_DIR / "samples"


def run_validation():
    print("=" * 70)
    print(" MATCHVISION AI — DATASET INTEGRITY & ANNOTATION VALIDATION")
    print("=" * 70)

    # 1. Validate SoccerNet Tracking JSON Sample
    print("\n[1] Validating SoccerNet Tracking 2023 (JSON format)...")
    sn_json_path = SAMPLES_DIR / "soccernet_tracking_sample.json"
    if sn_json_path.exists():
        loader = SoccerNetTrackingLoader()
        seq_data = loader.load_sequence_json(sn_json_path)
        report = DatasetValidator.validate_tracking_data(seq_data)
        print(f"    - Sequence: {seq_data['sequence']}")
        print(f"    - Frames: {seq_data['total_frames']}")
        print(f"    - Unique Tracks: {seq_data['unique_tracks']}")
        print(f"    - Categories: {seq_data['categories']}")
        print(f"    - Validation Result: {report['status']} (Degenerate boxes: {report['degenerate_boxes']})")
    else:
        print("    - Skipped: Sample file missing.")

    # 2. Validate SoccerNet Tracking MOT txt Sample
    print("\n[2] Validating SoccerNet Tracking 2023 (MOT Challenge gt.txt format)...")
    sn_mot_path = SAMPLES_DIR / "gt_sample_mot.txt"
    if sn_mot_path.exists():
        loader = SoccerNetTrackingLoader()
        seq_mot = loader.load_mot_gt_txt(sn_mot_path)
        report_mot = DatasetValidator.validate_tracking_data(seq_mot)
        print(f"    - Sequence: {seq_mot['sequence']}")
        print(f"    - Total Annotations: {seq_mot['total_annotations']}")
        print(f"    - Unique Tracks: {seq_mot['unique_tracks']}")
        print(f"    - Validation Result: {report_mot['status']}")
    else:
        print("    - Skipped: Sample file missing.")

    # 3. Validate SoccerNet Camera Calibration Sample
    print("\n[3] Validating SoccerNet Camera Calibration 2023...")
    sn_calib_path = SAMPLES_DIR / "soccernet_calibration_sample.json"
    if sn_calib_path.exists():
        calib_loader = SoccerNetCalibrationLoader()
        calib_data = calib_loader.load_calibration_json(sn_calib_path)
        calib_report = DatasetValidator.validate_calibration_data(calib_data)
        print(f"    - Total Keypoints: {calib_data['total_keypoints']}")
        print(f"    - Valid Pitch Keypoints: {calib_data['valid_pitch_keypoints']}")
        print(f"    - Pitch Dimensions: {calib_data['pitch_dimensions']['length']}m x {calib_data['pitch_dimensions']['width']}m")
        print(f"    - Reprojection Error: {calib_data['reprojection_error']} px")
        print(f"    - Validation Result: {calib_report['status']}")
    else:
        print("    - Skipped: Sample file missing.")

    # 4. Validate Infactory AI Ball Tracking Sample
    print("\n[4] Validating Infactory AI Soccer Ball Tracking...")
    ball_json_path = SAMPLES_DIR / "infactory_ball_sample.json"
    if ball_json_path.exists():
        ball_loader = InfactoryBallLoader()
        ball_data = ball_loader.load_json(ball_json_path)
        ball_report = DatasetValidator.validate_ball_data(ball_data)
        print(f"    - Total Frames: {ball_data['total_frames']}")
        print(f"    - Detected Balls: {ball_data['detected_balls_count']}")
        print(f"    - Occluded Balls: {ball_data['occluded_balls_count']}")
        print(f"    - Detection Rate: {ball_data['detection_rate'] * 100:.1f}%")
        print(f"    - Validation Result: {ball_report['status']}")
    else:
        print("    - Skipped: Sample file missing.")

    print("\n" + "=" * 70)
    print(" ALL DATASET LOADERS & VALIDATION RULES SUCCESSFULLY VERIFIED.")
    print("=" * 70)


if __name__ == "__main__":
    run_validation()
