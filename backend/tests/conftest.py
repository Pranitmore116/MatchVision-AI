"""Test configuration and fixtures."""
import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure app is importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import Base, get_db
from app.core.config import settings
from app.main import app


# Test database
TEST_DATABASE_URL = "sqlite:///./test_matchvision.db"
test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


# Create a temporary storage directory for tests
_test_storage = tempfile.mkdtemp(prefix="matchvision_test_")
_original_storage = settings.STORAGE_BASE_PATH


@pytest.fixture(autouse=True)
def setup_test_db():
    """Set up test database before each test."""
    # Override storage
    settings.STORAGE_BASE_PATH = Path(_test_storage)
    settings.ensure_storage_dirs()
    
    # Create tables
    Base.metadata.create_all(bind=test_engine)
    
    # Override dependency
    app.dependency_overrides[get_db] = override_get_db
    
    yield
    
    # Teardown - drop all tables
    Base.metadata.drop_all(bind=test_engine)
    
    # Restore original storage path
    settings.STORAGE_BASE_PATH = _original_storage


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def db_session():
    """Create a database session for direct DB operations in tests."""
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def sample_video_bytes():
    """Generate minimal valid-looking bytes for testing upload (not a real video)."""
    return b"\x00" * 1024  # 1KB of null bytes


@pytest.fixture
def sample_video_id(client, db_session):
    """Create a sample video record directly in the DB and return its ID."""
    from app.models.video import Video
    
    video_id = str(uuid.uuid4())
    stored_filename = f"{uuid.uuid4()}.mp4"
    
    # Create a dummy file on disk
    video_path = settings.videos_path / stored_filename
    video_path.write_bytes(b"\x00" * 512)
    
    video = Video(
        id=video_id,
        original_filename="test_match.mp4",
        stored_filename=stored_filename,
        file_size=512,
        mime_type="video/mp4",
        validation_status="valid",
        metadata_status="extracted",
        status="ready",
        duration=90.0,
        fps=30.0,
        width=1920,
        height=1080,
        frame_count=2700,
        codec="h264",
    )
    db_session.add(video)
    db_session.commit()
    
    return video_id
