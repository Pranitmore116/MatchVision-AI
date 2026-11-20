"""Analysis job database model."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.core.database import Base


class AnalysisJob(Base):
    """Analysis job model for tracking video processing jobs."""
    __tablename__ = "analysis_jobs"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    video_id = Column(String(36), ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    job_type = Column(String(50), nullable=False, default="full_analysis")
    status = Column(String(20), nullable=False, default="queued")
    # Status values: queued, validating, preprocessing, processing, completed, failed, cancelled
    progress = Column(Float, nullable=True, default=0.0)
    progress_message = Column(String(500), nullable=True)
    config = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    video = relationship("Video", back_populates="analysis_jobs")
    
    def __repr__(self) -> str:
        return f"<AnalysisJob(id={self.id}, video_id={self.video_id}, status={self.status})>"
