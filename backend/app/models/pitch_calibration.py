"""Pitch calibration database model."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Float, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.core.database import Base


class PitchCalibration(Base):
    """Stores geometric homography calibration per video analysis."""
    __tablename__ = "pitch_calibrations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    job_id = Column(String(36), ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False, unique=True)
    video_id = Column(String(36), ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    
    # Pitch dimensions in standard metric units (meters)
    pitch_length = Column(Float, nullable=False, default=105.0)
    pitch_width = Column(Float, nullable=False, default=68.0)
    
    # 3x3 Homography Matrix serialized as 9-element float array: [h00, h01, h02, ...]
    homography_matrix = Column(JSON, nullable=True)
    
    # Selected point correspondences: [{"image_point": [u, v], "pitch_point": [x, y], "name": "center_spot"}, ...]
    correspondences = Column(JSON, nullable=False, default=list)
    
    # Calibration validation telemetry
    reprojection_error = Column(Float, nullable=True)  # RMSE in pixels
    quality_score = Column(Float, nullable=True)       # 0.0 to 1.0 confidence
    status = Column(String(20), nullable=False, default="uncalibrated")  # uncalibrated, calibrated, degraded
    
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    job = relationship("AnalysisJob")
    video = relationship("Video")

    def __repr__(self) -> str:
        return f"<PitchCalibration(id={self.id}, job_id={self.job_id}, status={self.status})>"
