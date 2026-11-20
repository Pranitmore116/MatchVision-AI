"""Tests for video API endpoints."""
import io
import uuid


class TestVideoEndpoints:
    """Test video CRUD endpoints."""
    
    def test_list_videos_empty(self, client):
        """Test listing videos when none exist."""
        response = client.get("/api/videos")
        assert response.status_code == 200
        data = response.json()
        assert data["videos"] == []
        assert data["total"] == 0
        assert data["skip"] == 0
        assert data["limit"] == 50
    
    def test_list_videos_pagination(self, client):
        """Test listing videos with pagination parameters."""
        response = client.get("/api/videos?skip=0&limit=10")
        assert response.status_code == 200
        data = response.json()
        assert data["skip"] == 0
        assert data["limit"] == 10
    
    def test_get_video_not_found(self, client):
        """Test getting a non-existent video."""
        fake_id = str(uuid.uuid4())
        response = client.get(f"/api/videos/{fake_id}")
        assert response.status_code == 404
        assert response.json()["detail"] == "Video not found"
    
    def test_get_video_exists(self, client, sample_video_id):
        """Test getting an existing video."""
        response = client.get(f"/api/videos/{sample_video_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == sample_video_id
        assert data["original_filename"] == "test_match.mp4"
        assert data["status"] == "ready"
        assert data["validation_status"] == "valid"
        assert data["duration"] == 90.0
        assert data["fps"] == 30.0
        assert data["width"] == 1920
        assert data["height"] == 1080
    
    def test_delete_video(self, client, sample_video_id):
        """Test deleting a video."""
        # Delete
        response = client.delete(f"/api/videos/{sample_video_id}")
        assert response.status_code == 204
        
        # Verify it's gone
        response = client.get(f"/api/videos/{sample_video_id}")
        assert response.status_code == 404
    
    def test_delete_video_not_found(self, client):
        """Test deleting a non-existent video."""
        fake_id = str(uuid.uuid4())
        response = client.delete(f"/api/videos/{fake_id}")
        assert response.status_code == 404
    
    def test_upload_invalid_extension(self, client):
        """Test uploading a file with invalid extension."""
        file_content = b"\x00" * 100
        response = client.post(
            "/api/videos/upload",
            files={"file": ("test.txt", io.BytesIO(file_content), "text/plain")},
        )
        assert response.status_code == 400
        assert "Unsupported file format" in response.json()["detail"]
    
    def test_upload_empty_file(self, client):
        """Test uploading an empty file."""
        response = client.post(
            "/api/videos/upload",
            files={"file": ("test.mp4", io.BytesIO(b""), "video/mp4")},
        )
        assert response.status_code == 400
        assert "empty" in response.json()["detail"].lower()
    
    def test_upload_video_creates_record(self, client):
        """Test that uploading creates a database record (even if validation fails for fake data)."""
        file_content = b"\x00\x00\x00\x1c\x66\x74\x79\x70" + b"\x00" * 1016  # 1KB fake mp4
        response = client.post(
            "/api/videos/upload",
            files={"file": ("match_recording.mp4", io.BytesIO(file_content), "video/mp4")},
        )
        # Should succeed even if the video isn't valid OpenCV content
        assert response.status_code == 201
        data = response.json()
        assert "video" in data
        assert data["video"]["original_filename"] == "match_recording.mp4"
        assert data["video"]["file_size"] == 1024
        assert "message" in data
    
    def test_list_videos_after_upload(self, client, sample_video_id):
        """Test listing videos returns uploaded video."""
        response = client.get("/api/videos")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1
        ids = [v["id"] for v in data["videos"]]
        assert sample_video_id in ids
    
    def test_stream_video(self, client, sample_video_id):
        """Test streaming a video file."""
        response = client.get(f"/api/videos/{sample_video_id}/stream")
        assert response.status_code == 200
        assert "video" in response.headers.get("content-type", "")
    
    def test_stream_video_not_found(self, client):
        """Test streaming a non-existent video."""
        fake_id = str(uuid.uuid4())
        response = client.get(f"/api/videos/{fake_id}/stream")
        assert response.status_code == 404
    
    def test_thumbnail_not_found(self, client, sample_video_id):
        """Test getting thumbnail when none generated."""
        response = client.get(f"/api/videos/{sample_video_id}/thumbnail")
        # No thumbnail was generated for our test fixture
        assert response.status_code == 404
    
    def test_dashboard_stats_with_video(self, client, sample_video_id):
        """Test dashboard stats reflect uploaded video."""
        response = client.get("/api/dashboard/stats")
        assert response.status_code == 200
        data = response.json()
        assert data["total_videos"] >= 1
        assert data["total_storage_bytes"] > 0
