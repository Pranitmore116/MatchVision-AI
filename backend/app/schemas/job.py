"""Analysis job Pydantic schemas."""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class AnalysisConfig(BaseModel):
    """Analysis configuration."""
    detection_confidence: float = Field(default=0.5, ge=0.0, le=1.0, description="Detection confidence threshold")
    frame_sample_rate: int = Field(default=1, ge=1, le=30, description="Process every Nth frame")
    processing_mode: str = Field(default="standard", description="Processing mode: standard, fast, detailed")
    max_frames: Optional[int] = Field(default=None, ge=10, description="Optional limit on total frames to analyze")


class JobCreate(BaseModel):
    """Schema for creating a job."""
    config: Optional[AnalysisConfig] = None


class JobResponse(BaseModel):
    """Job response schema."""
    id: str
    video_id: str
    job_type: str
    status: str
    progress: Optional[float] = None
    progress_message: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class JobListResponse(BaseModel):
    """Response for listing jobs."""
    jobs: List[JobResponse]
    total: int
    skip: int
    limit: int
