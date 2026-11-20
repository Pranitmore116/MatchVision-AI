"""Analysis job API endpoints."""
import logging
from typing import Optional
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.video import Video
from app.schemas.job import JobResponse, JobListResponse, JobCreate, AnalysisConfig
from app.services.job_service import job_service
from app.services.storage_service import storage_service
from app.services.processing_service import processing_pipeline

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Jobs"])


@router.get("/jobs", response_model=JobListResponse)
def list_jobs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """List all analysis jobs."""
    jobs, total = job_service.get_jobs(db, skip=skip, limit=limit, status_filter=status)
    return JobListResponse(
        jobs=[JobResponse.model_validate(j) for j in jobs],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: str, db: Session = Depends(get_db)):
    """Get a specific job by ID."""
    job = job_service.get_job(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobResponse.model_validate(job)


@router.get("/jobs/{job_id}/progress")
def get_job_progress(job_id: str, db: Session = Depends(get_db)):
    """Get real-time job progress, current stage, and status message."""
    job = job_service.get_job(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    metrics = (job.config or {}).get("metrics", {}) if job.config else {}

    return {
        "job_id": job.id,
        "video_id": job.video_id,
        "status": job.status,
        "progress": job.progress or 0.0,
        "progress_message": job.progress_message,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "metrics": metrics,
    }


@router.post("/videos/{video_id}/analyze", response_model=JobResponse, status_code=201)
def create_analysis_job(
    video_id: str,
    body: Optional[JobCreate] = None,
    db: Session = Depends(get_db),
):
    """Create and trigger an analysis job for a video."""
    try:
        config = {}
        if body and body.config:
            config = body.config.model_dump()
        
        video = db.query(Video).filter(Video.id == video_id).first()
        if not video:
            raise HTTPException(status_code=400, detail=f"Video not found: {video_id}")

        video_path = storage_service.get_video_path(video.stored_filename)
        if not video_path or not video_path.exists():
            raise HTTPException(status_code=404, detail="Video file missing from storage disk.")

        job = job_service.create_job(db, video_id=video_id, config=config)

        # Trigger actual asynchronous CV processing pipeline
        processing_pipeline.start_processing(
            job_id=job.id,
            video_path=video_path,
            config=config
        )

        return JobResponse.model_validate(job)
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to create analysis job: {e}")
        raise HTTPException(status_code=500, detail="Failed to create analysis job")


@router.post("/jobs/{job_id}/cancel", response_model=JobResponse)
def cancel_job(job_id: str, db: Session = Depends(get_db)):
    """Cancel an analysis job."""
    try:
        # Signal cancellation to active thread worker if running
        processing_pipeline.stop_processing(job_id)
        
        job = job_service.cancel_job(db, job_id)
        return JobResponse.model_validate(job)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
