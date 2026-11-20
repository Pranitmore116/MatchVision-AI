"""Tests for utility functions."""
from app.utils.file_utils import (
    sanitize_filename,
    generate_storage_filename,
    validate_file_extension,
    get_mime_type_from_extension,
    format_file_size,
    format_duration,
)


class TestSanitizeFilename:
    """Test filename sanitization."""
    
    def test_normal_filename(self):
        assert sanitize_filename("match.mp4") == "match.mp4"
    
    def test_path_traversal(self):
        result = sanitize_filename("../../etc/passwd")
        assert ".." not in result
        assert "/" not in result
    
    def test_null_bytes(self):
        result = sanitize_filename("video\x00.mp4")
        assert "\x00" not in result
    
    def test_special_characters(self):
        result = sanitize_filename("match<>|.mp4")
        assert "<" not in result
        assert ">" not in result
    
    def test_hidden_file(self):
        result = sanitize_filename(".hidden.mp4")
        assert not result.startswith(".")
    
    def test_empty_after_sanitize(self):
        result = sanitize_filename("...")
        assert result == "unnamed_video"
    
    def test_long_filename(self):
        long_name = "a" * 300 + ".mp4"
        result = sanitize_filename(long_name)
        assert len(result) <= 200


class TestGenerateStorageFilename:
    """Test storage filename generation."""
    
    def test_preserves_extension(self):
        result = generate_storage_filename("video.mp4")
        assert result.endswith(".mp4")
    
    def test_unique_names(self):
        name1 = generate_storage_filename("video.mp4")
        name2 = generate_storage_filename("video.mp4")
        assert name1 != name2
    
    def test_lowercase_extension(self):
        result = generate_storage_filename("video.MP4")
        assert result.endswith(".mp4")


class TestValidateFileExtension:
    """Test file extension validation."""
    
    def test_valid_extension(self):
        allowed = [".mp4", ".mov", ".avi"]
        assert validate_file_extension("video.mp4", allowed) is True
    
    def test_invalid_extension(self):
        allowed = [".mp4", ".mov", ".avi"]
        assert validate_file_extension("video.txt", allowed) is False
    
    def test_case_insensitive(self):
        allowed = [".mp4"]
        assert validate_file_extension("video.MP4", allowed) is True


class TestGetMimeType:
    """Test MIME type detection."""
    
    def test_mp4(self):
        assert get_mime_type_from_extension("video.mp4") == "video/mp4"
    
    def test_mov(self):
        assert get_mime_type_from_extension("video.mov") == "video/quicktime"
    
    def test_avi(self):
        assert get_mime_type_from_extension("video.avi") == "video/x-msvideo"
    
    def test_mkv(self):
        assert get_mime_type_from_extension("video.mkv") == "video/x-matroska"


class TestFormatFileSize:
    """Test file size formatting."""
    
    def test_bytes(self):
        assert format_file_size(500) == "500.0 B"
    
    def test_kilobytes(self):
        assert format_file_size(1024) == "1.0 KB"
    
    def test_megabytes(self):
        assert format_file_size(1024 * 1024) == "1.0 MB"
    
    def test_gigabytes(self):
        assert format_file_size(1024 * 1024 * 1024) == "1.0 GB"
    
    def test_zero(self):
        assert format_file_size(0) == "0 B"


class TestFormatDuration:
    """Test duration formatting."""
    
    def test_seconds_only(self):
        assert format_duration(45.0) == "0:45"
    
    def test_minutes_and_seconds(self):
        assert format_duration(125.0) == "2:05"
    
    def test_hours(self):
        assert format_duration(3661.0) == "1:01:01"
    
    def test_none(self):
        assert format_duration(None) == "Unknown"
    
    def test_zero(self):
        assert format_duration(0) == "Unknown"
    
    def test_negative(self):
        assert format_duration(-5.0) == "Unknown"
