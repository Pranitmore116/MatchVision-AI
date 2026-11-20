"""Analysis job service."""
import uuid
import logging
from datetime import datetime
from typing import Optional, List, Tuple

from sqlalchemy.orm import Session

from app.models.analysis_job import AnalysisJob
from app.models.video import Video

logger = logging.getLogger(__name__)


class JobService:
    """Service for managing analysis jobs."""
    
    @staticmethod
    def create_job(
        db: Session,
        video_id: str,
        config: Optional[dict] = None,
        job_type: str = "full_analysis"
    ) -> AnalysisJob:
        """Create a new analysis job."""
        # Verify video exists and is ready
        video = db.query(Video).filter(Video.id == video_id).first()
        if not video:
            raise ValueError(f"Video not found: {video_id}")
        
        if video.validation_status != "valid":
            raise ValueError(f"Video is not valid for analysis (status: {video.validation_status})")
        
        # Create job
        job = AnalysisJob(
            id=str(uuid.uuid4()),
            video_id=video_id,
            job_type=job_type,
            status="queued",
            progress=0.0,
            progress_message="Job queued, waiting for processing pipeline",
            config=config,
            created_at=datetime.utcnow(),
        )
        
        # Update video status
        video.status = "analyzing"
        
        db.add(job)
        db.commit()
        db.refresh(job)
        
        logger.info(f"Created analysis job {job.id} for video {video_id}")
        return job
    
    @staticmethod
    def get_jobs(
        db: Session,
        skip: int = 0,
        limit: int = 50,
        status_filter: Optional[str] = None
    ) -> Tuple[List[AnalysisJob], int]:
        """Get list of jobs with pagination and optional filtering."""
        query = db.query(AnalysisJob)
        
        if status_filter:
            query = query.filter(AnalysisJob.status == status_filter)
        
        total = query.count()
        jobs = (
            query.order_by(AnalysisJob.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        return jobs, total
    
    @staticmethod
    def get_job(db: Session, job_id: str) -> Optional[AnalysisJob]:
        """Get a single job by ID (supports full UUID or short prefix)."""
        return db.query(AnalysisJob).filter(
            (AnalysisJob.id == job_id) | (AnalysisJob.id.like(f"{job_id}%"))
        ).first()
    
    @staticmethod
    def cancel_job(db: Session, job_id: str) -> AnalysisJob:
        """Cancel an analysis job if possible."""
        job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
        if not job:
            raise ValueError(f"Job not found: {job_id}")
        
        cancellable_statuses = ["queued", "validating", "preprocessing", "processing"]
        if job.status not in cancellable_statuses:
            raise ValueError(
                f"Job cannot be cancelled (current status: {job.status}). "
                f"Only jobs with status {cancellable_statuses} can be cancelled."
            )
        
        job.status = "cancelled"
        job.completed_at = datetime.utcnow()
        job.progress_message = "Job cancelled by user"
        
        # Update video status back to ready
        video = db.query(Video).filter(Video.id == job.video_id).first()
        if video and video.status == "analyzing":
            # Only revert if no other active jobs
            active_jobs = (
                db.query(AnalysisJob)
                .filter(
                    AnalysisJob.video_id == job.video_id,
                    AnalysisJob.id != job_id,
                    AnalysisJob.status.in_(["queued", "validating", "preprocessing", "processing"])
                )
                .count()
            )
            if active_jobs == 0:
                video.status = "ready"
        
        db.commit()
        db.refresh(job)
        
        logger.info(f"Cancelled job {job_id}")
        return job
    
    @staticmethod
    def update_job_status(
        db: Session,
        job_id: str,
        status: str,
        progress: Optional[float] = None,
        message: Optional[str] = None,
        error: Optional[str] = None
    ) -> Optional[AnalysisJob]:
        """Update job status and progress."""
        job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
        if not job:
            return None
        
        job.status = status
        if progress is not None:
            job.progress = progress
        if message is not None:
            job.progress_message = message
        if error is not None:
            job.error_message = error
        
        if status in ("processing", "validating", "preprocessing") and not job.started_at:
            job.started_at = datetime.utcnow()
        
        if status in ("completed", "failed", "cancelled"):
            job.completed_at = datetime.utcnow()
        
        db.commit()
        db.refresh(job)
        return job


job_service = JobService()
