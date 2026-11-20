"""File utility functions."""
import os
import re
import uuid
import mimetypes
from pathlib import Path
from typing import List, Optional


def sanitize_filename(filename: str) -> str:
    """Remove dangerous characters from a filename."""
    # Get just the basename
    name = os.path.basename(filename)
    # Remove any path separators
    name = name.replace("/", "").replace("\\", "")
    # Remove null bytes
    name = name.replace("\x00", "")
    # Remove other dangerous characters but keep dots, hyphens, underscores
    name = re.sub(r'[^\w\s\-.]', '', name)
    # Remove leading dots (hidden files)
    name = name.lstrip('.')
    # Limit length
    if len(name) > 200:
        ext = Path(name).suffix
        name = name[:200-len(ext)] + ext
    return name or "unnamed_video"


def generate_storage_filename(original_filename: str) -> str:
    """Generate a unique storage filename preserving the extension."""
    ext = Path(original_filename).suffix.lower()
    return f"{uuid.uuid4()}{ext}"


def get_file_size(filepath: Path) -> int:
    """Get file size in bytes."""
    return filepath.stat().st_size if filepath.exists() else 0


def validate_file_extension(filename: str, allowed_extensions: List[str]) -> bool:
    """Check if the file extension is in the allowed list."""
    ext = Path(filename).suffix.lower()
    return ext in allowed_extensions


def get_mime_type_from_extension(filename: str) -> Optional[str]:
    """Get MIME type based on file extension."""
    mime_map = {
        ".mp4": "video/mp4",
        ".mov": "video/quicktime",
        ".avi": "video/x-msvideo",
        ".mkv": "video/x-matroska",
    }
    ext = Path(filename).suffix.lower()
    return mime_map.get(ext, mimetypes.guess_type(filename)[0])


def format_file_size(size_bytes: int) -> str:
    """Format file size to human-readable string."""
    if size_bytes == 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    unit_index = 0
    size = float(size_bytes)
    while size >= 1024 and unit_index < len(units) - 1:
        size /= 1024
        unit_index += 1
    return f"{size:.1f} {units[unit_index]}"


def format_duration(seconds: Optional[float]) -> str:
    """Format duration in seconds to human-readable string."""
    if seconds is None or seconds <= 0:
        return "Unknown"
    
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"
