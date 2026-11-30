"""Application configuration using pydantic-settings."""
import os
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings."""
    APP_NAME: str = "MatchVision AI"
    APP_VERSION: str = "1.0.0"
    APP_DESCRIPTION: str = "AI-Powered Soccer Match Intelligence & Tactical Analytics Platform"
    DEBUG: bool = False
    
    # Database (anchored to backend directory so working directory changes never diverge DB)
    DATABASE_URL: str = f"sqlite:///{(Path(__file__).parent.parent.parent / 'matchvision.db').as_posix()}"
    
    # Storage
    STORAGE_BASE_PATH: Path = Path(__file__).parent.parent.parent / "storage"
    
    # Upload limits
    MAX_UPLOAD_SIZE_MB: int = 500
    MAX_UPLOAD_SIZE_BYTES: int = 500 * 1024 * 1024
    
    # Allowed formats
    ALLOWED_VIDEO_EXTENSIONS: List[str] = [".mp4", ".mov", ".avi", ".mkv"]
    ALLOWED_MIME_TYPES: List[str] = [
        "video/mp4", "video/quicktime", "video/x-msvideo",
        "video/x-matroska", "video/avi"
    ]
    
    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:8000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8000",
        "https://pranitmore116.github.io",
    ]
    
    # API
    API_PREFIX: str = "/api"
    
    @property
    def videos_path(self) -> Path:
        path = self.STORAGE_BASE_PATH / "videos" / "original"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @property
    def thumbnails_path(self) -> Path:
        path = self.STORAGE_BASE_PATH / "thumbnails"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @property
    def processed_path(self) -> Path:
        path = self.STORAGE_BASE_PATH / "processed"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @property
    def exports_path(self) -> Path:
        path = self.STORAGE_BASE_PATH / "exports"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @property
    def temp_path(self) -> Path:
        path = self.STORAGE_BASE_PATH / "temporary"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    def ensure_storage_dirs(self) -> None:
        """Ensure all storage directories exist."""
        _ = self.videos_path
        _ = self.thumbnails_path
        _ = self.processed_path
        _ = self.exports_path
        _ = self.temp_path
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
