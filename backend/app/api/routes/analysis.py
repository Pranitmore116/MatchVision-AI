"""
Analysis results retrieval and annotated video streaming API endpoints.
"""
import logging
from typing import Optional
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.analysis_job import AnalysisJob
from app.services.processing_service import processing_pipeline
from app.services.storage_service import storage_service
from app.utilities.video_stream import range_requests_response

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/analysis", tags=["Analysis"])


@router.get("/{job_id}")
def get_analysis_summary(job_id: str, db: Session = Depends(get_db)):
    """Get structured summary and metadata of a completed analysis job."""
    job = db.query(AnalysisJob).filter((AnalysisJob.id == job_id) | (AnalysisJob.id.like(f"{job_id}%"))).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")

    results = processing_pipeline.get_results(job_id)
    if not results:
        # Return fallback status info if processing or incomplete
        return {
            "job_id": job.id,
            "video_id": job.video_id,
            "status": job.status,
            "progress": job.progress,
            "progress_message": job.progress_message,
            "results_available": False,
            "metadata": (job.config or {}).get("metrics", {}),
        }

    return {
        "job_id": job.id,
        "video_id": job.video_id,
        "status": job.status,
        "results_available": True,
        "metadata": results.get("metadata", {}),
        "tracks_summary": results.get("tracks_summary", {}),
        "ball_summary": results.get("ball_summary", {}),
        "total_frames_analyzed": len(results.get("frames", [])),
    }


@router.get("/{job_id}/detections")
def get_analysis_detections(
    job_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db)
):
    """Get paginated frame-by-frame detections."""
    results = processing_pipeline.get_results(job_id)
    if not results or "frames" not in results:
        raise HTTPException(status_code=404, detail="Analysis detection data not found for this job.")

    frames = results["frames"]
    total = len(frames)
    paginated_frames = frames[skip : skip + limit]

    return {
        "job_id": job_id,
        "total_frames": total,
        "skip": skip,
        "limit": limit,
        "frames": paginated_frames,
    }


@router.get("/{job_id}/tracks")
def get_analysis_tracks(job_id: str, db: Session = Depends(get_db)):
    """Get summarized player tracks, trajectories, and team assignments."""
    results = processing_pipeline.get_results(job_id)
    if not results:
        raise HTTPException(status_code=404, detail="Tracking results not available for this job.")

    return {
        "job_id": job_id,
        "tracks_summary": results.get("tracks_summary", {}),
        "reid_summary": results.get("metadata", {}).get("reid_summary", {}) or results.get("reid_summary", {}),
        "metadata": results.get("metadata", {}),
    }


@router.get("/{job_id}/ball")
def get_analysis_ball(job_id: str, db: Session = Depends(get_db)):
    """Get ball tracking trajectory and possession metrics."""
    results = processing_pipeline.get_results(job_id)
    if not results:
        raise HTTPException(status_code=404, detail="Ball tracking results not available for this job.")

    return {
        "job_id": job_id,
        "ball_summary": results.get("ball_summary", {}),
    }


@router.get("/{job_id}/video")
def stream_annotated_video(
    job_id: str,
    request: Request,
    download: bool = Query(False, description="Whether to trigger file download instead of inline streaming"),
    db: Session = Depends(get_db)
):
    """Stream the generated annotated output video with bounding boxes and overlays supporting HTTP 206 Byte-Range seeking."""
    video_path = processing_pipeline.get_annotated_video_path(job_id)
    if not video_path or not video_path.exists():
        raise HTTPException(status_code=404, detail="Annotated video not found or not yet generated.")

    return range_requests_response(
        file_path=video_path,
        request=request,
        media_type="video/mp4",
        download=download,
        filename=f"{job_id}_annotated.mp4" if download else None,
    )
