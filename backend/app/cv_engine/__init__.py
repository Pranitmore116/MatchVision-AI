"""
MatchVision AI - Computer Vision & Deep Learning Engine
Package for object detection, multi-object tracking, team classification,
ball analytics, and video rendering.
"""

from .config import cv_settings
from .pipeline import SoccerCVPipeline

__all__ = ["cv_settings", "SoccerCVPipeline"]
