# MatchVision AI — Dataset Integration & Benchmark Specification

This document details the official sources, licenses, annotation formats, loader architecture, validation protocols, and access instructions for all datasets integrated into **MatchVision AI**.

---

## 1. Overview of Integrated Datasets

MatchVision AI integrates three complementary soccer computer vision datasets:

| Dataset | Primary Task | Classes Covered | Access / License | Workspace Status |
| :--- | :--- | :--- | :--- | :--- |
| **SoccerNet Tracking 2023** | Multi-Object Detection & Tracking | Player, Goalkeeper, Referee, Ball | Academic NDA / Non-Commercial | Loaders & sample suite ready; full archive requires user credentials |
| **SoccerNet Camera Calibration 2023** | 2D Pitch Keypoints & Homography | 32 Pitch Landmarks, Boundary & Zone Lines | Academic NDA / Non-Commercial | Loaders & sample suite ready; full archive requires user credentials |
| **Infactory AI Soccer Ball Tracking** | Dedicated High-Speed Football Detection | Football (including motion blur & occlusion) | CC-BY-4.0 / Public Open Access | Loaders & sample suite ready; direct download supported |

---

## 2. Dataset Details & Licenses

### A. SoccerNet Tracking 2023
- **Official Source**: [SoccerNet Tracking Challenge (KAUST & University of Liège)](https://www.soccer-net.org/tasks/tracking)
- **License**: SoccerNet Non-Commercial Academic Research License.
- **Access Protocol**:
  - Raw 1080p broadcast video sequences and tracking annotations are distributed via password-protected ZIP archives hosted on Google Drive / Baidu.
  - To obtain the download token, users must submit the official research form on [https://www.soccer-net.org/data](https://www.soccer-net.org/data).
  - *Zero-Bypass Policy*: MatchVision AI strictly respects these academic terms and provides direct CLI arguments to consume user-provided credentials without circumventing authorization.
- **Annotation Formats**:
  - **SoccerNet JSON** (`Labels-tracking.json`): Comprehensive sequence metadata with bounding boxes `[x, y, w, h]`, track IDs, category labels, and team assignments.
  - **MOT Challenge format** (`gt.txt`): `<frame_id>,<track_id>,<x>,<y>,<w>,<h>,<conf>,<class_id>,<visibility>` conforming to standard MOT16/MOT20 benchmarks.

### B. SoccerNet Camera Calibration 2023
- **Official Source**: [SoccerNet Camera Calibration Challenge](https://www.soccer-net.org/tasks/camera-calibration)
- **License**: SoccerNet Non-Commercial Academic Research License.
- **Access Protocol**: Governed by the same SoccerNet data access protocol.
- **Annotation Format**:
  - `Labels-calibration.json`: Contains 2D image coordinates `[u, v]` mapped to standard 3D/2D metric pitch coordinates `[X, Y]` (FIFA 105m × 68m model), pitch lines (`Touchline`, `Halfway line`, `Penalty arc`), and ground-truth camera homography matrices.

### C. Infactory AI Soccer Ball Tracking
- **Official Source**: [Infactory AI Ball Tracking / Roboflow Open Soccer](https://huggingface.co/datasets/infactory-ai/ball-tracking)
- **License**: Creative Commons Attribution 4.0 International (CC-BY-4.0).
- **Access Protocol**: Publicly accessible without authentication gates.
- **Annotation Formats**:
  - **Infactory JSON**: Contains frame-by-frame ball visibility flags (`clear`, `motion_blurred`, `occluded`, `out_of_frame`), bounding boxes, and center coordinates.
  - **YOLO Normalized TXT**: Standard `<class_id> <x_center> <y_center> <width> <height>` normalized coordinates.

---

## 3. Directory Architecture

All raw video clips, images, and model weights are kept strictly outside Git via `.gitignore`:

```text
datasets/
├── soccernet_tracking/        # Full SoccerNet Tracking sequences (untracked)
├── soccernet_calibration/     # Full SoccerNet Camera Calibration files (untracked)
├── infactory_ball/            # Full Infactory AI Ball images and labels (untracked)
└── samples/                   # Curated deterministic sample suites (tracked for verification)
    ├── soccernet_tracking_sample.json
    ├── gt_sample_mot.txt
    ├── soccernet_calibration_sample.json
    ├── infactory_ball_sample.json
    └── infactory_ball_yolo_sample.txt

backend/app/datasets/
├── __init__.py
├── soccernet_tracking_loader.py    # Parsers for SoccerNet JSON & MOT Challenge gt.txt
├── soccernet_calibration_loader.py # Parsers for pitch keypoints, lines & homographies
├── infactory_ball_loader.py        # Parsers for ball tracking JSON & YOLO txt
├── dataset_validator.py            # Geometric & semantic integrity auditor
└── annotation_converter.py         # Converts to MS-COCO, YOLO, and MOT formats

scripts/
├── download_datasets.py            # Dataset status checker & authenticated downloader
├── validate_datasets.py            # Dataset integrity audit runner
└── train_detector.py               # Pre-flight compute check & YOLOv8 fine-tuning scaffold
```

---

## 4. Dataset Loaders & Parsers Reference

### SoccerNetTrackingLoader
Located at [soccernet_tracking_loader.py](file:///c:/Users/Admin/Desktop/cv%201/backend/app/datasets/soccernet_tracking_loader.py).
- **Methods**:
  - `load_sequence_json(json_path)`: Parses sequence metadata, resolution, categories, and per-frame `GroundTruthObject` instances.
  - `load_mot_gt_txt(txt_path, img_w, img_h)`: Parses MOT challenge formatted annotation text.
  - `get_frame_ground_truth(sequence_data, frame_idx)`: Extracts frame detections directly compatible with `DetectionMetricsCalculator.evaluate_predictions()`.

### SoccerNetCalibrationLoader
Located at [soccernet_calibration_loader.py](file:///c:/Users/Admin/Desktop/cv%201/backend/app/datasets/soccernet_calibration_loader.py).
- **Methods**:
  - `load_calibration_json(json_path)`: Extracts pitch keypoints, lines, camera matrix, and calculates reprojection error against `HomographyTransformer`.
  - `convert_to_calibration_payload(calibration_data)`: Converts dataset keypoints into a payload directly consumable by `POST /api/analysis/{id}/calibration`.

### InfactoryBallLoader
Located at [infactory_ball_loader.py](file:///c:/Users/Admin/Desktop/cv%201/backend/app/datasets/infactory_ball_loader.py).
- **Methods**:
  - `load_json(json_path)`: Parses ball detection continuity, occlusion flags, and ball pixel diameters.
  - `load_yolo_txt(txt_path, img_w, img_h)`: Un-normalizes YOLO coordinates to image pixel bounding boxes.

### AnnotationConverter
Located at [annotation_converter.py](file:///c:/Users/Admin/Desktop/cv%201/backend/app/datasets/annotation_converter.py).
- **Methods**:
  - `soccernet_to_coco(sequence_data, output_json_path)`: Converts tracking sequences into standard MS-COCO annotations.
  - `soccernet_to_yolo_txt_lines(objects, img_w, img_h)`: Generates normalized YOLO training label lines.
  - `pipeline_predictions_to_mot_format(frames_predictions)`: Formats CV pipeline output into MOTChallenge text for TrackEval benchmarking.

---

## 5. Verification & Validation Commands

### Run Dataset Validation
Audit sample annotations and verify parsing integrity:
```powershell
.\backend\venv\Scripts\python.exe scripts/validate_datasets.py
```

### Run Status & Access Check
Audit download availability and inspect access instructions:
```powershell
.\backend\venv\Scripts\python.exe scripts/download_datasets.py --status
```

### Run Automated Unit Tests
Execute the dataset loader and pipeline integration test suite:
```powershell
.\backend\venv\Scripts\python.exe -m pytest backend/tests/test_dataset_loaders.py -v
```

---

## 6. How to Download the Full SoccerNet Datasets

To download the complete multi-gigabyte match splits:

1. **Obtain Password Token**: Register with an academic or research email at [https://www.soccer-net.org/data](https://www.soccer-net.org/data).
2. **Execute Downloader**:
   ```powershell
   .\backend\venv\Scripts\python.exe scripts/download_datasets.py --soccernet-password "YOUR_SOCCERNET_PASSWORD"
   ```
3. **Manual Archive Placement**:
   If you have already downloaded the SoccerNet archives:
   - Extract tracking sequences to `datasets/soccernet_tracking/`
   - Extract calibration annotations to `datasets/soccernet_calibration/`
   The loaders will automatically discover and parse any `.json` or `gt.txt` files placed in these directories.

---

## 7. Model Training & Evaluation Pre-Flight Checks

Before initiating model fine-tuning on full datasets, run the hardware inspection utility:
```powershell
.\backend\venv\Scripts\python.exe scripts/train_detector.py --dry-run
```
This utility:
- Verifies CUDA GPU and available VRAM (minimum 8.0 GB recommended for batch size 16).
- Audits system RAM and free disk space.
- Generates `datasets/soccernet_yolo.yaml` with soccer-specific classes (`player`, `goalkeeper`, `referee`, `ball`).
- Validates train/val splits to prevent data leakage between match sequences.
