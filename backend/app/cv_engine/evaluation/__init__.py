"""CV Evaluation package."""
from .detection_metrics import DetectionMetricsCalculator
from .tracking_metrics import TrackingMetricsCalculator

__all__ = ["DetectionMetricsCalculator", "TrackingMetricsCalculator"]
