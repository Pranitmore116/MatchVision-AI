"""Video database model."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, Text
from sqlalchemy.orm import relationship
from app.core.database import Base


class Video(Base):
    """Video model for storing uploaded video information."""
    __tablename__ = "videos"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False, unique=True)
    file_size = Column(Integer, nullable=False)  # bytes
    duration = Column(Float, nullable=True)  # seconds
    fps = Column(Float, nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    frame_count = Column(Integer, nullable=True)
    codec = Column(String(50), nullable=True)
    mime_type = Column(String(100), nullable=True)
    thumbnail_path = Column(String(500), nullable=True)
    validation_status = Column(String(20), nullable=False, default="pending")  # pending, valid, invalid
    metadata_status = Column(String(20), nullable=False, default="pending")  # pending, extracted, failed
    status = Column(String(20), nullable=False, default="uploaded")  # uploaded, ready, analyzing, analyzed, error
    upload_timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    
    # Relationships
    analysis_jobs = relationship("AnalysisJob", back_populates="video", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<Video(id={self.id}, filename={self.original_filename}, status={self.status})>"
