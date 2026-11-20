"""Dashboard Pydantic schemas."""
from pydantic import BaseModel


class DashboardStats(BaseModel):
    """Dashboard statistics."""
    total_videos: int = 0
    total_jobs: int = 0
    completed_jobs: int = 0
    failed_jobs: int = 0
    total_duration: float = 0.0
    total_storage_bytes: int = 0


class SystemStatus(BaseModel):
    """System status information."""
    backend_status: str = "online"
    database_status: str = "connected"
    storage_status: str = "available"
    storage_used_bytes: int = 0
    storage_path_accessible: bool = True
    cv_pipeline_available: bool = False
    ffmpeg_available: bool = False
