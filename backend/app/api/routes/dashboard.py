"""Dashboard API endpoints."""
import shutil
from datetime import datetime
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import get_db
from app.core.config import settings
from app.models.video import Video
from app.models.analysis_job import AnalysisJob
from app.schemas.dashboard import DashboardStats, SystemStatus
from app.services.storage_service import storage_service
from app.services.processing_service import processing_pipeline

router = APIRouter(tags=["Dashboard"])


@router.get("/dashboard/stats", response_model=DashboardStats)
def get_dashboard_stats(db: Session = Depends(get_db)):
    """Get dashboard statistics from the database."""
    total_videos = db.query(func.count(Video.id)).scalar() or 0
    total_jobs = db.query(func.count(AnalysisJob.id)).scalar() or 0
    completed_jobs = (
        db.query(func.count(AnalysisJob.id))
        .filter(AnalysisJob.status == "completed")
        .scalar() or 0
    )
    failed_jobs = (
        db.query(func.count(AnalysisJob.id))
        .filter(AnalysisJob.status == "failed")
        .scalar() or 0
    )
    total_duration = (
        db.query(func.sum(Video.duration))
        .filter(Video.duration.isnot(None))
        .scalar() or 0.0
    )
    total_storage = (
        db.query(func.sum(Video.file_size))
        .scalar() or 0
    )
    
    return DashboardStats(
        total_videos=total_videos,
        total_jobs=total_jobs,
        completed_jobs=completed_jobs,
        failed_jobs=failed_jobs,
        total_duration=float(total_duration),
        total_storage_bytes=int(total_storage),
    )


@router.get("/system/status", response_model=SystemStatus)
def get_system_status():
    """Get system status information."""
    storage_info = storage_service.get_storage_info()
    
    # Check FFmpeg availability
    ffmpeg_available = False
    try:
        import subprocess
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True, text=True, timeout=5
        )
        ffmpeg_available = result.returncode == 0
    except Exception:
        pass
    
    return SystemStatus(
        backend_status="online",
        database_status="connected",
        storage_status="available" if storage_info["storage_path_accessible"] else "unavailable",
        storage_used_bytes=storage_info["total_size_bytes"],
        storage_path_accessible=storage_info["storage_path_accessible"],
        cv_pipeline_available=processing_pipeline.is_available(),
        ffmpeg_available=ffmpeg_available,
    )
