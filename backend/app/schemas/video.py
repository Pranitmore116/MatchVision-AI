"""Video Pydantic schemas."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class VideoBase(BaseModel):
    """Base video schema."""
    original_filename: str
    file_size: int
    

class VideoResponse(BaseModel):
    """Video response schema."""
    id: str
    original_filename: str
    stored_filename: str
    file_size: int
    duration: Optional[float] = None
    fps: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    frame_count: Optional[int] = None
    codec: Optional[str] = None
    mime_type: Optional[str] = None
    thumbnail_path: Optional[str] = None
    validation_status: str
    metadata_status: str
    status: str
    upload_timestamp: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class VideoListResponse(BaseModel):
    """Response for listing videos."""
    videos: List[VideoResponse]
    total: int
    skip: int
    limit: int


class VideoUploadResponse(BaseModel):
    """Response after uploading a video."""
    video: VideoResponse
    message: str
    warnings: List[str] = []
