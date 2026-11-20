"""Tests for health and root endpoints."""


class TestHealthEndpoints:
    """Test health check endpoints."""
    
    def test_root_endpoint(self, client):
        """Test the root endpoint returns app info."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["app"] == "MatchVision AI"
        assert "version" in data
        assert "docs" in data
        assert "api" in data
    
    def test_health_check(self, client):
        """Test the health check endpoint."""
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["app_name"] == "MatchVision AI"
        assert "version" in data
        assert "timestamp" in data
    
    def test_system_status(self, client):
        """Test the system status endpoint."""
        response = client.get("/api/system/status")
        assert response.status_code == 200
        data = response.json()
        assert data["backend_status"] == "online"
        assert data["database_status"] == "connected"
        assert "storage_status" in data
        assert "storage_used_bytes" in data
        assert "cv_pipeline_available" in data
        assert isinstance(data["cv_pipeline_available"], bool)
    
    def test_dashboard_stats_empty(self, client):
        """Test dashboard stats with no data."""
        response = client.get("/api/dashboard/stats")
        assert response.status_code == 200
        data = response.json()
        assert data["total_videos"] == 0
        assert data["total_jobs"] == 0
        assert data["completed_jobs"] == 0
        assert data["failed_jobs"] == 0
        assert data["total_duration"] == 0.0
        assert data["total_storage_bytes"] == 0
