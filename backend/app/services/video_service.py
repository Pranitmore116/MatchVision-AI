"""Video service for handling video upload, validation, and management."""
import os
import uuid
import logging
import mimetypes
from pathlib import Path
from typing import Optional, Tuple, List
from datetime import datetime

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.video import Video
from app.utils.file_utils import (
    sanitize_filename, generate_storage_filename,
    validate_file_extension, get_mime_type_from_extension
)

logger = logging.getLogger(__name__)

# Chunk size for reading uploaded files (8MB)
UPLOAD_CHUNK_SIZE = 8 * 1024 * 1024


class VideoService:
    """Service for video operations."""
    
    @staticmethod
    async def upload_video(file: UploadFile, db: Session) -> Tuple[Video, List[str]]:
        """
        Upload and process a video file.
        Returns (Video, warnings).
        """
        warnings: List[str] = []
        
        # Validate filename
        if not file.filename:
            raise ValueError("No filename provided")
        
        original_filename = sanitize_filename(file.filename)
        
        # Validate extension
        ext = Path(original_filename).suffix.lower()
        if not validate_file_extension(original_filename, settings.ALLOWED_VIDEO_EXTENSIONS):
            raise ValueError(
                f"Unsupported file format: {ext}. "
                f"Allowed formats: {', '.join(settings.ALLOWED_VIDEO_EXTENSIONS)}"
            )
        
        # Generate storage filename
        stored_filename = generate_storage_filename(original_filename)
        storage_path = settings.videos_path / stored_filename
        
        # Save file with size tracking
        file_size = 0
        try:
            with open(storage_path, "wb") as buffer:
                while True:
                    chunk = await file.read(UPLOAD_CHUNK_SIZE)
                    if not chunk:
                        break
                    file_size += len(chunk)
                    if file_size > settings.MAX_UPLOAD_SIZE_BYTES:
                        # Clean up partial file
                        buffer.close()
                        if storage_path.exists():
                            os.remove(storage_path)
                        raise ValueError(
                            f"File exceeds maximum upload size of {settings.MAX_UPLOAD_SIZE_MB}MB"
                        )
                    buffer.write(chunk)
        except ValueError:
            raise
        except Exception as e:
            if storage_path.exists():
                os.remove(storage_path)
            raise ValueError(f"Failed to save uploaded file: {str(e)}")
        
        if file_size == 0:
            if storage_path.exists():
                os.remove(storage_path)
            raise ValueError("Uploaded file is empty")
        
        return VideoService._finalize_video(
            storage_path=storage_path,
            original_filename=original_filename,
            stored_filename=stored_filename,
            file_size=file_size,
            db=db,
        )

    @staticmethod
    def _finalize_video(
        storage_path: Path,
        original_filename: str,
        stored_filename: str,
        file_size: int,
        db: Session
    ) -> Tuple[Video, List[str]]:
        """Validate, extract metadata, create database entry and return (Video, warnings)."""
        warnings: List[str] = []
        
        # Detect MIME type
        mime_type = get_mime_type_from_extension(original_filename)
        
        # Create database record
        video = Video(
            id=str(uuid.uuid4()),
            original_filename=original_filename,
            stored_filename=stored_filename,
            file_size=file_size,
            mime_type=mime_type,
            validation_status="pending",
            metadata_status="pending",
            status="uploaded",
        )
        
        # Try to validate and extract metadata
        try:
            is_valid = VideoService._validate_video(storage_path)
            video.validation_status = "valid" if is_valid else "invalid"
            if not is_valid:
                warnings.append("Video file may be corrupted or in an unsupported format")
        except Exception as e:
            video.validation_status = "invalid"
            warnings.append(f"Video validation failed: {str(e)}")
            logger.warning(f"Video validation failed for {original_filename}: {e}")
        
        # Extract metadata if valid
        if video.validation_status == "valid":
            try:
                metadata = VideoService._extract_metadata(storage_path)
                video.duration = metadata.get("duration")
                video.fps = metadata.get("fps")
                video.width = metadata.get("width")
                video.height = metadata.get("height")
                video.frame_count = metadata.get("frame_count")
                video.codec = metadata.get("codec")
                video.metadata_status = "extracted"
            except Exception as e:
                video.metadata_status = "failed"
                warnings.append(f"Metadata extraction failed: {str(e)}")
                logger.warning(f"Metadata extraction failed for {original_filename}: {e}")
            
            # Try to generate thumbnail
            try:
                thumbnail_filename = VideoService._generate_thumbnail(storage_path, video.id)
                if thumbnail_filename:
                    video.thumbnail_path = thumbnail_filename
            except Exception as e:
                warnings.append(f"Thumbnail generation failed: {str(e)}")
                logger.warning(f"Thumbnail generation failed for {original_filename}: {e}")
            
            video.status = "ready"
        else:
            video.status = "uploaded"
            video.metadata_status = "failed"
        
        # Save to database
        db.add(video)
        db.commit()
        db.refresh(video)
        
        return video, warnings

    @staticmethod
    async def upload_chunk(
        upload_id: str,
        chunk_index: int,
        total_chunks: int,
        original_filename: str,
        chunk_file: UploadFile,
        db: Session
    ) -> Tuple[Optional[Video], List[str], bool]:
        """
        Store a single chunk of a multipart upload.
        When chunk_index == total_chunks - 1, reassemble all chunks into the final video file.
        Returns (video, warnings, is_complete).
        """
        clean_filename = sanitize_filename(original_filename)
        ext = Path(clean_filename).suffix.lower()
        if not validate_file_extension(clean_filename, settings.ALLOWED_VIDEO_EXTENSIONS):
            raise ValueError(
                f"Unsupported file format: {ext}. "
                f"Allowed formats: {', '.join(settings.ALLOWED_VIDEO_EXTENSIONS)}"
            )

        clean_upload_id = sanitize_filename(upload_id)
        temp_dir = settings.temp_path / clean_upload_id
        temp_dir.mkdir(parents=True, exist_ok=True)
        chunk_path = temp_dir / f"{chunk_index}.chunk"

        content = await chunk_file.read()
        with open(chunk_path, "wb") as f:
            f.write(content)

        if chunk_index < total_chunks - 1:
            return None, [], False

        # All chunks received - assemble final video
        stored_filename = generate_storage_filename(clean_filename)
        storage_path = settings.videos_path / stored_filename

        total_size = 0
        with open(storage_path, "wb") as outfile:
            for i in range(total_chunks):
                part = temp_dir / f"{i}.chunk"
                if not part.exists():
                    raise ValueError(f"Missing chunk {i} of {total_chunks}")
                with open(part, "rb") as infile:
                    data = infile.read()
                    total_size += len(data)
                    outfile.write(data)

        # Cleanup temp directory
        try:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception as e:
            logger.warning(f"Failed to remove temp chunk directory {temp_dir}: {e}")

        video, warnings = VideoService._finalize_video(
            storage_path=storage_path,
            original_filename=clean_filename,
            stored_filename=stored_filename,
            file_size=total_size,
            db=db,
        )
        return video, warnings, True
    
    @staticmethod
    def get_videos(db: Session, skip: int = 0, limit: int = 50) -> Tuple[List[Video], int]:
        """Get list of videos with pagination."""
        total = db.query(Video).count()
        videos = (
            db.query(Video)
            .order_by(Video.upload_timestamp.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        return videos, total
    
    @staticmethod
    def get_video(db: Session, video_id: str) -> Optional[Video]:
        """Get a single video by ID."""
        return db.query(Video).filter(Video.id == video_id).first()
    
    @staticmethod
    def delete_video(db: Session, video_id: str) -> bool:
        """Delete a video and all associated jobs, thumbnails, and processed CV artifacts."""
        from app.models.analysis_job import AnalysisJob
        from app.services.processing_service import processing_pipeline

        video = db.query(Video).filter(Video.id == video_id).first()
        if not video:
            return False

        # Delete processed outputs & cached telemetry for every job tied to this video
        jobs = db.query(AnalysisJob).filter(AnalysisJob.video_id == video_id).all()
        for job in jobs:
            processing_pipeline._results_cache.pop(job.id, None)
            if job.output_video_path:
                out_vid = settings.processed_path / job.output_video_path
                if out_vid.exists():
                    try:
                        os.remove(out_vid)
                    except Exception as e:
                        logger.error(f"Failed to delete processed video {out_vid}: {e}")
            if job.results_json_path:
                out_json = settings.processed_path / job.results_json_path
                if out_json.exists():
                    try:
                        os.remove(out_json)
                    except Exception as e:
                        logger.error(f"Failed to delete results JSON {out_json}: {e}")

        # Delete original video file
        video_path = settings.videos_path / video.stored_filename
        if video_path.exists():
            try:
                os.remove(video_path)
            except Exception as e:
                logger.error(f"Failed to delete video file {video_path}: {e}")

        # Delete thumbnail
        if video.thumbnail_path:
            thumb_path = settings.thumbnails_path / video.thumbnail_path
            if thumb_path.exists():
                try:
                    os.remove(thumb_path)
                except Exception as e:
                    logger.error(f"Failed to delete thumbnail {thumb_path}: {e}")

        # Delete from database (cascades to jobs & calibrations)
        db.delete(video)
        db.commit()
        return True

    @staticmethod
    def delete_all_videos(db: Session) -> int:
        """Delete all videos and associated processed artifacts to restore a clean workspace."""
        videos = db.query(Video).all()
        deleted = 0
        for v in videos:
            if VideoService.delete_video(db, v.id):
                deleted += 1
        return deleted
    
    @staticmethod
    def _validate_video(filepath: Path) -> bool:
        """Validate that a file is a readable video."""
        try:
            import cv2
            cap = cv2.VideoCapture(str(filepath))
            if not cap.isOpened():
                return False
            ret, frame = cap.read()
            cap.release()
            return ret
        except Exception:
            return False
    
    @staticmethod
    def _extract_metadata(filepath: Path) -> dict:
        """Extract video metadata using OpenCV."""
        import cv2
        metadata = {}
        
        cap = cv2.VideoCapture(str(filepath))
        if not cap.isOpened():
            raise ValueError("Cannot open video file")
        
        try:
            metadata["fps"] = cap.get(cv2.CAP_PROP_FPS)
            metadata["frame_count"] = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            metadata["width"] = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            metadata["height"] = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            # Calculate duration
            if metadata["fps"] and metadata["fps"] > 0 and metadata["frame_count"] > 0:
                metadata["duration"] = metadata["frame_count"] / metadata["fps"]
            else:
                metadata["duration"] = None
            
            # Get codec
            fourcc = int(cap.get(cv2.CAP_PROP_FOURCC))
            if fourcc > 0:
                codec = "".join([chr((fourcc >> 8 * i) & 0xFF) for i in range(4)])
                metadata["codec"] = codec.strip()
            else:
                metadata["codec"] = None
                
        finally:
            cap.release()
        
        return metadata
    
    @staticmethod
    def _generate_thumbnail(filepath: Path, video_id: str) -> Optional[str]:
        """Generate a thumbnail from the video's first few seconds."""
        import cv2
        
        cap = cv2.VideoCapture(str(filepath))
        if not cap.isOpened():
            return None
        
        try:
            # Try to get a frame from ~1 second in
            fps = cap.get(cv2.CAP_PROP_FPS) or 30
            target_frame = int(fps)  # 1 second in
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            
            if total_frames > 0 and target_frame >= total_frames:
                target_frame = max(0, total_frames // 2)
            
            cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
            ret, frame = cap.read()
            
            if not ret:
                # Fall back to first frame
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret, frame = cap.read()
            
            if not ret:
                return None
            
            # Resize for thumbnail (max 320px wide)
            height, width = frame.shape[:2]
            if width > 320:
                scale = 320 / width
                new_width = 320
                new_height = int(height * scale)
                frame = cv2.resize(frame, (new_width, new_height))
            
            # Save thumbnail
            thumbnail_filename = f"{video_id}_thumb.jpg"
            thumbnail_path = settings.thumbnails_path / thumbnail_filename
            cv2.imwrite(str(thumbnail_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            
            return thumbnail_filename
        finally:
            cap.release()


video_service = VideoService()
