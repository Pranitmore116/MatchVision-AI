"""Tests for analysis job API endpoints."""
import uuid


class TestJobEndpoints:
    """Test analysis job endpoints."""
    
    def test_list_jobs_empty(self, client):
        """Test listing jobs when none exist."""
        response = client.get("/api/jobs")
        assert response.status_code == 200
        data = response.json()
        assert data["jobs"] == []
        assert data["total"] == 0
    
    def test_get_job_not_found(self, client):
        """Test getting a non-existent job."""
        fake_id = str(uuid.uuid4())
        response = client.get(f"/api/jobs/{fake_id}")
        assert response.status_code == 404
    
    def test_create_job_video_not_found(self, client):
        """Test creating a job for non-existent video."""
        fake_id = str(uuid.uuid4())
        response = client.post(f"/api/videos/{fake_id}/analyze")
        assert response.status_code == 400
        assert "not found" in response.json()["detail"].lower()
    
    def test_create_job_success(self, client, sample_video_id):
        """Test creating an analysis job."""
        response = client.post(f"/api/videos/{sample_video_id}/analyze")
        assert response.status_code == 201
        data = response.json()
        assert data["video_id"] == sample_video_id
        assert data["status"] == "queued"
        assert data["job_type"] == "full_analysis"
        assert "id" in data
        assert data["progress"] is not None
    
    def test_create_job_with_config(self, client, sample_video_id):
        """Test creating a job with custom config."""
        config = {
            "config": {
                "detection_confidence": 0.7,
                "frame_sample_rate": 5,
                "processing_mode": "fast"
            }
        }
        response = client.post(
            f"/api/videos/{sample_video_id}/analyze",
            json=config,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["config"]["detection_confidence"] == 0.7
        assert data["config"]["frame_sample_rate"] == 5
    
    def test_get_job_after_create(self, client, sample_video_id):
        """Test retrieving a created job."""
        # Create
        create_resp = client.post(f"/api/videos/{sample_video_id}/analyze")
        job_id = create_resp.json()["id"]
        
        # Retrieve
        response = client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == job_id
        assert data["video_id"] == sample_video_id
    
    def test_list_jobs_after_create(self, client, sample_video_id):
        """Test listing jobs after creating one."""
        client.post(f"/api/videos/{sample_video_id}/analyze")
        
        response = client.get("/api/jobs")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1
    
    def test_list_jobs_filter_by_status(self, client, sample_video_id):
        """Test filtering jobs by status."""
        client.post(f"/api/videos/{sample_video_id}/analyze")
        
        # Filter by queued
        response = client.get("/api/jobs?status=queued")
        assert response.status_code == 200
        data = response.json()
        assert all(j["status"] == "queued" for j in data["jobs"])
        
        # Filter by completed (should be empty)
        response = client.get("/api/jobs?status=completed")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
    
    def test_cancel_job(self, client, sample_video_id):
        """Test cancelling a job."""
        # Create a job
        create_resp = client.post(f"/api/videos/{sample_video_id}/analyze")
        job_id = create_resp.json()["id"]
        
        # Cancel it
        response = client.post(f"/api/jobs/{job_id}/cancel")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "cancelled"
        assert data["completed_at"] is not None
    
    def test_cancel_job_not_found(self, client):
        """Test cancelling a non-existent job."""
        fake_id = str(uuid.uuid4())
        response = client.post(f"/api/jobs/{fake_id}/cancel")
        assert response.status_code == 400
    
    def test_cancel_already_cancelled(self, client, sample_video_id):
        """Test cancelling an already cancelled job."""
        # Create and cancel
        create_resp = client.post(f"/api/videos/{sample_video_id}/analyze")
        job_id = create_resp.json()["id"]
        client.post(f"/api/jobs/{job_id}/cancel")
        
        # Try cancelling again
        response = client.post(f"/api/jobs/{job_id}/cancel")
        assert response.status_code == 400
        assert "cannot be cancelled" in response.json()["detail"].lower()
    
    def test_video_status_updates_on_job_create(self, client, sample_video_id):
        """Test that video status changes to 'analyzing' when job is created."""
        client.post(f"/api/videos/{sample_video_id}/analyze")
        
        response = client.get(f"/api/videos/{sample_video_id}")
        assert response.status_code == 200
        assert response.json()["status"] == "analyzing"
    
    def test_video_status_reverts_on_cancel(self, client, sample_video_id):
        """Test that video status reverts when all jobs are cancelled."""
        create_resp = client.post(f"/api/videos/{sample_video_id}/analyze")
        job_id = create_resp.json()["id"]
        
        client.post(f"/api/jobs/{job_id}/cancel")
        
        response = client.get(f"/api/videos/{sample_video_id}")
        assert response.status_code == 200
        assert response.json()["status"] == "ready"
