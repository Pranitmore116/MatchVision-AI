"""Tests for CV and Analysis REST endpoints."""
import pytest
from app.cv_engine.detection.detection_models import ModelRegistry


def test_cv_status_endpoint(client):
    response = client.get("/api/cv/status")
    assert response.status_code == 200
    data = response.json()
    assert data["available"] is True
    assert "device" in data
    assert "supported_operations" in data
    assert "object_detection" in data["supported_operations"]


def test_cv_models_endpoint(client):
    response = client.get("/api/cv/models")
    assert response.status_code == 200
    data = response.json()
    assert "models" in data
    assert len(data["models"]) >= len(ModelRegistry.MODELS)
    assert any(m["model_id"] == "yolov8n.pt" for m in data["models"])


def test_cv_evaluate_detection_ground_truth_required(client):
    response = client.post("/api/cv/evaluate/detection", json={})
    assert response.status_code == 200
    data = response.json()
    assert data["evaluation_status"] == "ground_truth_required"
    assert data["overall_precision"] is None


def test_cv_evaluate_detection_with_ground_truth(client):
    preds = [
        {"bbox": [10, 10, 50, 50], "class_name": "player", "confidence": 0.95},
        {"bbox": [100, 100, 150, 150], "class_name": "player", "confidence": 0.85},
    ]
    gt = [
        {"bbox": [10, 10, 50, 50], "class_name": "player"},
        {"bbox": [200, 200, 250, 250], "class_name": "player"},
    ]
    response = client.post(
        "/api/cv/evaluate/detection",
        json={"predictions": preds, "ground_truth": gt, "iou_threshold": 0.5},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["evaluation_status"] == "evaluated"
    assert data["overall_precision"] == 0.5
    assert data["overall_recall"] == 0.5


def test_cv_evaluate_tracking_ground_truth_required(client):
    response = client.post("/api/cv/evaluate/tracking", json={})
    assert response.status_code == 200
    data = response.json()
    assert data["evaluation_status"] == "ground_truth_required"


def test_analysis_summary_nonexistent(client):
    response = client.get("/api/analysis/nonexistent-job-id")
    assert response.status_code == 404


def test_analysis_video_not_found(client):
    response = client.get("/api/analysis/nonexistent-job-id/video")
    assert response.status_code == 404
