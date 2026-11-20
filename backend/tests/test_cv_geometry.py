"""Tests for CV geometry utilities."""
import pytest
import numpy as np

from app.cv_engine.utilities.geometry import (
    box_area, box_center, box_bottom_center, box_iou, batch_box_iou, clamp_box, euclidean_distance
)


def test_box_area():
    assert box_area([0, 0, 10, 10]) == 100.0
    assert box_area([5, 5, 5, 5]) == 0.0
    assert box_area([10, 20, 30, 50]) == 600.0


def test_box_center():
    cx, cy = box_center([10, 20, 30, 40])
    assert cx == 20.0
    assert cy == 30.0


def test_box_bottom_center():
    bx, by = box_bottom_center([10, 20, 30, 40])
    assert bx == 20.0
    assert by == 40.0


def test_box_iou_identical():
    b = [10, 10, 50, 50]
    assert box_iou(b, b) == 1.0


def test_box_iou_disjoint():
    b1 = [0, 0, 10, 10]
    b2 = [20, 20, 30, 30]
    assert box_iou(b1, b2) == 0.0


def test_box_iou_partial():
    b1 = [0, 0, 20, 20]  # area 400
    b2 = [10, 0, 30, 20]  # area 400, intersection 10x20 = 200, union = 600
    iou = box_iou(b1, b2)
    assert pytest.approx(iou, rel=1e-3) == 200.0 / 600.0


def test_batch_box_iou():
    b1 = np.array([[0, 0, 10, 10], [10, 10, 20, 20]], dtype=np.float32)
    b2 = np.array([[0, 0, 10, 10], [50, 50, 60, 60]], dtype=np.float32)
    ious = batch_box_iou(b1, b2)
    assert ious.shape == (2, 2)
    assert ious[0, 0] == 1.0
    assert ious[0, 1] == 0.0


def test_clamp_box():
    clamped = clamp_box([-10, -5, 2000, 1500], max_width=1920, max_height=1080)
    assert clamped[0] == 0.0
    assert clamped[1] == 0.0
    assert clamped[2] == 1920.0
    assert clamped[3] == 1080.0


def test_euclidean_distance():
    d = euclidean_distance((0, 0), (3, 4))
    assert d == 5.0
