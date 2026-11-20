"""Storage service for managing file storage."""
import os
import logging
from pathlib import Path
from typing import Optional, Dict

from app.core.config import settings

logger = logging.getLogger(__name__)


class StorageService:
    """Service for managing file storage."""
    
    @staticmethod
    def get_storage_info() -> Dict:
        """Get storage usage information."""
        total_size = 0
        file_counts = {
            "videos": 0,
            "thumbnails": 0,
            "processed": 0,
        }
        
        # Count video files
        videos_path = settings.videos_path
        if videos_path.exists():
            for f in videos_path.iterdir():
                if f.is_file() and f.name != ".gitkeep":
                    total_size += f.stat().st_size
                    file_counts["videos"] += 1
        
        # Count thumbnails
        thumbs_path = settings.thumbnails_path
        if thumbs_path.exists():
            for f in thumbs_path.iterdir():
                if f.is_file() and f.name != ".gitkeep":
                    total_size += f.stat().st_size
                    file_counts["thumbnails"] += 1
        
        # Count processed
        processed_path = settings.processed_path
        if processed_path.exists():
            for f in processed_path.iterdir():
                if f.is_file() and f.name != ".gitkeep":
                    total_size += f.stat().st_size
                    file_counts["processed"] += 1
        
        return {
            "total_size_bytes": total_size,
            "file_counts": file_counts,
            "storage_path_accessible": settings.STORAGE_BASE_PATH.exists(),
        }
    
    @staticmethod
    def get_video_path(stored_filename: str) -> Optional[Path]:
        """Get the safe path for a stored video file."""
        # Prevent path traversal
        safe_name = Path(stored_filename).name
        if safe_name != stored_filename:
            logger.warning(f"Path traversal attempt detected: {stored_filename}")
            return None
        
        path = settings.videos_path / safe_name
        if not path.exists():
            return None
        
        # Verify the path is within the expected directory
        try:
            path.resolve().relative_to(settings.videos_path.resolve())
        except ValueError:
            logger.warning(f"Path traversal attempt: {path}")
            return None
        
        return path
    
    @staticmethod
    def get_thumbnail_path(filename: str) -> Optional[Path]:
        """Get the safe path for a thumbnail file."""
        safe_name = Path(filename).name
        if safe_name != filename:
            return None
        
        path = settings.thumbnails_path / safe_name
        if not path.exists():
            return None
        
        try:
            path.resolve().relative_to(settings.thumbnails_path.resolve())
        except ValueError:
            return None
        
        return path
    
    @staticmethod
    def cleanup_temp() -> int:
        """Clean up temporary files. Returns number of files cleaned."""
        count = 0
        temp_path = settings.temp_path
        if temp_path.exists():
            for f in temp_path.iterdir():
                if f.is_file() and f.name != ".gitkeep":
                    try:
                        os.remove(f)
                        count += 1
                    except Exception as e:
                        logger.error(f"Failed to clean temp file {f}: {e}")
        return count
    
    @staticmethod
    def safe_delete(filepath: Path) -> bool:
        """Safely delete a file."""
        try:
            if filepath.exists() and filepath.is_file():
                os.remove(filepath)
                return True
            return False
        except Exception as e:
            logger.error(f"Failed to delete {filepath}: {e}")
            return False


storage_service = StorageService()
