# tests/test_attachment_validator.py
"""Tests for attachment validation."""
import pytest
import tempfile
from pathlib import Path
from claude_remote_control.attachment_validator import (
    validate_attachments,
    AttachmentValidationError,
    ALLOWED_EXTENSIONS,
    MAX_TOTAL_SIZE_MB,
    MAX_ATTACHMENT_COUNT,
)


class TestValidateAttachments:
    """Tests for validate_attachments function."""

    def test_empty_list_returns_empty_errors(self):
        """Empty attachment list should return empty errors."""
        errors = validate_attachments([])
        assert errors == []

    def test_single_valid_file_returns_empty_errors(self):
        """A single valid file should return empty errors."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"test content")
            temp_path = f.name

        try:
            errors = validate_attachments([temp_path])
            assert errors == []
        finally:
            Path(temp_path).unlink()

    def test_multiple_valid_files_returns_empty_errors(self):
        """Multiple valid files should return empty errors."""
        files = []
        try:
            for ext in [".txt", ".pdf", ".png"]:
                with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as f:
                    f.write(b"test")
                    files.append(f.name)

            errors = validate_attachments(files)
            assert errors == []
        finally:
            for f in files:
                Path(f).unlink()

    def test_file_not_found_returns_error(self):
        """Non-existent file should return error."""
        errors = validate_attachments(["/nonexistent/path/file.txt"])
        assert len(errors) == 1
        assert errors[0].path == "/nonexistent/path/file.txt"
        assert "not found" in errors[0].reason.lower()

    def test_directory_returns_error(self):
        """Directory path should return error."""
        with tempfile.TemporaryDirectory() as tmpdir:
            errors = validate_attachments([tmpdir])
            assert len(errors) == 1
            assert "not a regular file" in errors[0].reason.lower()

    def test_disallowed_extension_returns_error(self):
        """File with disallowed extension should return error."""
        with tempfile.NamedTemporaryFile(suffix=".exe", delete=False) as f:
            f.write(b"test")
            temp_path = f.name

        try:
            errors = validate_attachments([temp_path])
            assert len(errors) == 1
            assert "not allowed" in errors[0].reason.lower()
        finally:
            Path(temp_path).unlink()

    def test_multiple_errors_all_reported(self):
        """Multiple invalid files should all be reported."""
        with tempfile.NamedTemporaryFile(suffix=".exe", delete=False) as f:
            f.write(b"test")
            exe_path = f.name

        try:
            errors = validate_attachments([
                "/nonexistent/file.txt",
                exe_path
            ])
            assert len(errors) == 2
        finally:
            Path(exe_path).unlink()


class TestTotalSizeLimit:
    """Tests for total size limit (15MB for all attachments combined)."""

    def test_total_size_exceeds_limit_returns_error(self):
        """Total size exceeding 15MB should return error."""
        files = []
        try:
            # Create multiple files that sum to > 15MB
            # File 1: 8MB
            with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
                f.write(b"x" * (8 * 1024 * 1024))
                files.append(f.name)
            # File 2: 8MB (total 16MB > 15MB)
            with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
                f.write(b"x" * (8 * 1024 * 1024))
                files.append(f.name)

            errors = validate_attachments(files)
            assert len(errors) == 1
            assert errors[0].path == ""
            assert "total size" in errors[0].reason.lower()
            assert "exceeds" in errors[0].reason.lower()
            assert "15" in errors[0].reason
        finally:
            for f in files:
                Path(f).unlink()

    def test_total_size_at_exact_limit_passes(self):
        """Total size at exactly 15MB should pass."""
        files = []
        try:
            # Create files that sum to exactly 15MB
            # File 1: 10MB
            with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
                f.write(b"x" * (10 * 1024 * 1024))
                files.append(f.name)
            # File 2: 5MB (total 15MB)
            with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
                f.write(b"x" * (5 * 1024 * 1024))
                files.append(f.name)

            errors = validate_attachments(files)
            assert errors == []
        finally:
            for f in files:
                Path(f).unlink()

    def test_single_file_at_15mb_passes(self):
        """Single file at exactly 15MB should pass."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"x" * (15 * 1024 * 1024))
            temp_path = f.name

        try:
            errors = validate_attachments([temp_path])
            assert errors == []
        finally:
            Path(temp_path).unlink()


class TestAttachmentCountLimit:
    """Tests for attachment count limit (10 files max)."""

    def test_exactly_10_files_passes(self):
        """Exactly 10 files should pass."""
        files = []
        try:
            for i in range(10):
                with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
                    f.write(b"test")
                    files.append(f.name)

            errors = validate_attachments(files)
            assert errors == []
        finally:
            for f in files:
                Path(f).unlink()

    def test_11_files_returns_error(self):
        """11 files should return error."""
        files = []
        try:
            for i in range(11):
                with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
                    f.write(b"test")
                    files.append(f.name)

            errors = validate_attachments(files)
            assert len(errors) == 1
            assert errors[0].path == ""
            assert "too many" in errors[0].reason.lower()
            assert "11" in errors[0].reason
            assert "10" in errors[0].reason
        finally:
            for f in files:
                Path(f).unlink()

    def test_count_exceeded_returns_early(self):
        """When count exceeded, should return early without checking files."""
        # Mix of existent and non-existent files
        files = ["/nonexistent/file.txt"] * 15

        errors = validate_attachments(files)
        # Should only have count error, not file not found errors
        assert len(errors) == 1
        assert "too many" in errors[0].reason.lower()


class TestConstants:
    """Tests for module constants."""

    def test_max_total_size_is_15_mb(self):
        """MAX_TOTAL_SIZE_MB should be 15."""
        assert MAX_TOTAL_SIZE_MB == 15

    def test_max_attachment_count_is_10(self):
        """MAX_ATTACHMENT_COUNT should be 10."""
        assert MAX_ATTACHMENT_COUNT == 10

    def test_allowed_extensions_include_common_types(self):
        """ALLOWED_EXTENSIONS should include common file types."""
        assert ".txt" in ALLOWED_EXTENSIONS
        assert ".pdf" in ALLOWED_EXTENSIONS
        assert ".png" in ALLOWED_EXTENSIONS
        assert ".zip" in ALLOWED_EXTENSIONS
        assert ".py" in ALLOWED_EXTENSIONS
        # Should not include dangerous types
        assert ".exe" not in ALLOWED_EXTENSIONS
        assert ".dll" not in ALLOWED_EXTENSIONS
