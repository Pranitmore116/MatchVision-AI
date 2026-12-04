"""Video API endpoints."""
import logging
from typing import Optional
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.schemas.video import VideoResponse, VideoListResponse, VideoUploadResponse
from app.services.video_service import video_service
from app.services.storage_service import storage_service
from app.utilities.video_stream import range_requests_response

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/videos", tags=["Videos"])


@router.get("", response_model=VideoListResponse)
def list_videos(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """List all uploaded videos."""
    videos, total = video_service.get_videos(db, skip=skip, limit=limit)
    return VideoListResponse(
        videos=[VideoResponse.model_validate(v) for v in videos],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{video_id}", response_model=VideoResponse)
def get_video(video_id: str, db: Session = Depends(get_db)):
    """Get a specific video by ID."""
    video = video_service.get_video(db, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return VideoResponse.model_validate(video)


@router.post("/upload", response_model=VideoUploadResponse, status_code=201)
async def upload_video(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a video file."""
    try:
        video, warnings = await video_service.upload_video(file, db)
        return VideoUploadResponse(
            video=VideoResponse.model_validate(video),
            message=f"Video '{video.original_filename}' uploaded successfully",
            warnings=warnings,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error during upload")


@router.post("/upload-chunk")
async def upload_video_chunk(
    upload_id: str = Form(...),
    chunk_index: int = Form(...),
    total_chunks: int = Form(...),
    original_filename: str = Form(...),
    chunk: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a single chunk of a large video to bypass reverse proxy/tunnel payload size limits."""
    try:
        video, warnings, is_complete = await video_service.upload_chunk(
            upload_id=upload_id,
            chunk_index=chunk_index,
            total_chunks=total_chunks,
            original_filename=original_filename,
            chunk_file=chunk,
            db=db,
        )
        if is_complete and video:
            return {
                "status": "complete",
                "video": VideoResponse.model_validate(video),
                "message": f"Video '{video.original_filename}' uploaded successfully",
                "warnings": warnings,
            }
        return {
            "status": "chunk_received",
            "chunk_index": chunk_index,
            "total_chunks": total_chunks,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Chunk upload failed: {e}")
        raise HTTPException(status_code=500, detail=f"Internal error during chunk upload: {str(e)}")


@router.delete("")
def delete_all_videos(db: Session = Depends(get_db)):
    """Delete all videos, jobs, and processed artifacts for a completely clean workspace."""
    count = video_service.delete_all_videos(db)
    return {"deleted_count": count, "message": f"Removed {count} video(s) and associated data."}


@router.delete("/{video_id}", status_code=204)
def delete_video(video_id: str, db: Session = Depends(get_db)):
    """Delete a video and its associated files."""
    deleted = video_service.delete_video(db, video_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Video not found")
    return None


@router.get("/{video_id}/stream")
def stream_video(video_id: str, request: Request, db: Session = Depends(get_db)):
    """Stream a video file for playback supporting HTTP 206 Partial Content byte ranges."""
    video = video_service.get_video(db, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    video_path = storage_service.get_video_path(video.stored_filename)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video file not found on disk")
    
    media_type = video.mime_type or "video/mp4"
    return range_requests_response(
        file_path=video_path,
        request=request,
        media_type=media_type,
        download=False,
        filename=video.original_filename,
    )


@router.get("/{video_id}/thumbnail")
def get_thumbnail(video_id: str, db: Session = Depends(get_db)):
    """Get the thumbnail for a video."""
    video = video_service.get_video(db, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    if not video.thumbnail_path:
        raise HTTPException(status_code=404, detail="No thumbnail available")
    
    thumb_path = storage_service.get_thumbnail_path(video.thumbnail_path)
    if not thumb_path:
        raise HTTPException(status_code=404, detail="Thumbnail file not found")
    
    return FileResponse(
        path=str(thumb_path),
        media_type="image/jpeg",
    )
