"""Tests for VideoService deletion, cascade cleanup, and CORS error responses."""
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.database import Base, get_db
from app.models.analysis_job import AnalysisJob
from app.models.pitch_calibration import PitchCalibration
from app.models.video import Video
from app.services.video_service import VideoService


def _make_temp_session(tmp_path: Path):
    db_file = tmp_path / "test_delete.db"
    engine = create_engine(
        f"sqlite:///{db_file}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_conn, _):
        dbapi_conn.cursor().execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session, engine


def test_delete_video_with_job_calibration_and_artifacts(tmp_path: Path, monkeypatch):
    """Deleting a video cleans up AnalysisJob, PitchCalibration, and {job_id}_* files."""
    monkeypatch.setattr(settings, "STORAGE_BASE_PATH", tmp_path)
    settings.videos_path.mkdir(parents=True, exist_ok=True)
    settings.processed_path.mkdir(parents=True, exist_ok=True)
    settings.thumbnails_path.mkdir(parents=True, exist_ok=True)

    (settings.videos_path / "v1.mp4").write_bytes(b"video-bytes")
    (settings.thumbnails_path / "v1.jpg").write_bytes(b"thumb-bytes")
    (settings.processed_path / "j1_annotated.mp4").write_bytes(b"annotated")
    (settings.processed_path / "j1_results.json").write_text("{}", encoding="utf-8")

    Session, engine = _make_temp_session(tmp_path)
    db = Session()
    try:
        video = Video(
            id="v1",
            original_filename="orig.mp4",
            stored_filename="v1.mp4",
            file_size=11,
            thumbnail_path="v1.jpg",
            status="uploaded",
        )
        job = AnalysisJob(id="j1", video_id="v1", status="completed")
        calib = PitchCalibration(id="c1", job_id="j1", video_id="v1", status="calibrated")
        db.add_all([video, job, calib])
        db.commit()

        assert VideoService.delete_video(db, "v1") is True
        assert VideoService.delete_video(db, "v1") is False

        assert db.query(Video).count() == 0
        assert db.query(AnalysisJob).count() == 0
        assert db.query(PitchCalibration).count() == 0
        assert not (settings.videos_path / "v1.mp4").exists()
        assert not (settings.thumbnails_path / "v1.jpg").exists()
        assert not (settings.processed_path / "j1_annotated.mp4").exists()
        assert not (settings.processed_path / "j1_results.json").exists()
    finally:
        db.close()
        engine.dispose()


def test_delete_all_videos_clears_workspace(tmp_path: Path, monkeypatch):
    """delete_all_videos removes every video, job, and calibration cleanly."""
    monkeypatch.setattr(settings, "STORAGE_BASE_PATH", tmp_path)
    settings.videos_path.mkdir(parents=True, exist_ok=True)
    settings.processed_path.mkdir(parents=True, exist_ok=True)
    settings.thumbnails_path.mkdir(parents=True, exist_ok=True)

    Session, engine = _make_temp_session(tmp_path)
    db = Session()
    try:
        for idx in ("a", "b"):
            (settings.videos_path / f"{idx}.mp4").write_bytes(b"v")
            db.add(
                Video(
                    id=f"vid-{idx}",
                    original_filename=f"{idx}.mp4",
                    stored_filename=f"{idx}.mp4",
                    file_size=1,
                    status="uploaded",
                )
            )
            db.add(AnalysisJob(id=f"job-{idx}", video_id=f"vid-{idx}", status="completed"))
            db.add(
                PitchCalibration(
                    id=f"cal-{idx}",
                    job_id=f"job-{idx}",
                    video_id=f"vid-{idx}",
                    status="calibrated",
                )
            )
        db.commit()

        deleted = VideoService.delete_all_videos(db)
        assert deleted == 2
        assert db.query(Video).count() == 0
        assert db.query(AnalysisJob).count() == 0
        assert db.query(PitchCalibration).count() == 0
    finally:
        db.close()
        engine.dispose()


def test_delete_endpoint_and_unhandled_error_cors_headers(tmp_path: Path, monkeypatch):
    """DELETE /api/videos/{id} succeeds end-to-end and 500s keep CORS + PNA headers."""
    from app.main import app

    monkeypatch.setattr(settings, "STORAGE_BASE_PATH", tmp_path)
    settings.videos_path.mkdir(parents=True, exist_ok=True)
    settings.processed_path.mkdir(parents=True, exist_ok=True)
    settings.thumbnails_path.mkdir(parents=True, exist_ok=True)

    Session, engine = _make_temp_session(tmp_path)
    db = Session()
    try:
        db.add(
            Video(
                id="vid-api-1",
                original_filename="clip.mp4",
                stored_filename="clip.mp4",
                file_size=1,
                status="uploaded",
            )
        )
        db.add(AnalysisJob(id="job-api-1", video_id="vid-api-1", status="completed"))
        db.add(
            PitchCalibration(
                id="cal-api-1",
                job_id="job-api-1",
                video_id="vid-api-1",
                status="calibrated",
            )
        )
        db.commit()
    finally:
        db.close()

    def _override_get_db():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        client = TestClient(app, raise_server_exceptions=False)
        headers = {
            "Origin": "https://pranitmore116.github.io",
            "Access-Control-Request-Private-Network": "true",
        }
        res_ok = client.delete("/api/videos/vid-api-1", headers=headers)
        assert res_ok.status_code == 204
        assert res_ok.headers.get("access-control-allow-origin") in ("*", "https://pranitmore116.github.io")
        assert res_ok.headers.get("access-control-allow-private-network") == "true"

        res_clear = client.delete("/api/videos", headers=headers)
        assert res_clear.status_code == 200
        assert res_clear.headers.get("access-control-allow-origin") in ("*", "https://pranitmore116.github.io")
        assert res_clear.headers.get("access-control-allow-private-network") == "true"

        @staticmethod
        def _boom(db, video_id):
            raise RuntimeError("boom")

        monkeypatch.setattr(VideoService, "delete_video", _boom)
        res_err = client.delete("/api/videos/any-id", headers=headers)
        assert res_err.status_code == 500
        assert "RuntimeError: boom" in res_err.json()["detail"]
        assert res_err.headers.get("access-control-allow-origin") in ("*", "https://pranitmore116.github.io")
        assert res_err.headers.get("access-control-allow-private-network") == "true"
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
