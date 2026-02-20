"""Tests for batch_sender.py module."""
import json
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock

from claude_remote_control.batch_sender import (
    get_pending_requests,
    build_request_details,
    cleanup_pending,
    BATCH_TIME_WINDOW_SECONDS,
)


class TestGetPendingRequests:
    """Tests for get_pending_requests function."""

    def test_empty_directory_returns_empty_list(self, tmp_path):
        """Test that non-existent directory returns empty list."""
        pending_dir = tmp_path / "pending"
        session_id = "test-session"

        result = get_pending_requests(pending_dir, session_id)
        assert result == []

    def test_single_request_within_time_window(self, tmp_path):
        """Test that recent request is included."""
        pending_dir = tmp_path / "pending"
        session_id = "test-session"
        session_dir = pending_dir / session_id
        session_dir.mkdir(parents=True)

        # Create a recent request
        request_data = {
            "id": "perm_abc123",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "request": {"tool": "Bash", "command": "ls"}
        }
        request_file = session_dir / "perm_abc123.json"
        request_file.write_text(json.dumps(request_data))

        result = get_pending_requests(pending_dir, session_id)
        assert len(result) == 1
        assert result[0]["id"] == "perm_abc123"

    def test_old_request_is_cleaned_up(self, tmp_path):
        """Test that old requests are removed and not included."""
        pending_dir = tmp_path / "pending"
        session_id = "test-session"
        session_dir = pending_dir / session_id
        session_dir.mkdir(parents=True)

        # Create an old request (older than time window)
        old_time = datetime.now(timezone.utc) - timedelta(seconds=BATCH_TIME_WINDOW_SECONDS + 10)
        old_request = {
            "id": "perm_old",
            "created_at": old_time.isoformat(),
            "request": {"tool": "Bash", "command": "old command"}
        }
        old_file = session_dir / "perm_old.json"
        old_file.write_text(json.dumps(old_request))

        result = get_pending_requests(pending_dir, session_id)
        assert len(result) == 0
        # Old file should be deleted
        assert not old_file.exists()

    def test_mixed_old_and_new_requests(self, tmp_path):
        """Test that only recent requests are included, old ones cleaned."""
        pending_dir = tmp_path / "pending"
        session_id = "test-session"
        session_dir = pending_dir / session_id
        session_dir.mkdir(parents=True)

        # Old request
        old_time = datetime.now(timezone.utc) - timedelta(seconds=100)
        old_request = {
            "id": "perm_old",
            "created_at": old_time.isoformat(),
            "request": {"tool": "Bash"}
        }
        old_file = session_dir / "perm_old.json"
        old_file.write_text(json.dumps(old_request))

        # New request
        new_request = {
            "id": "perm_new",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "request": {"tool": "Bash"}
        }
        new_file = session_dir / "perm_new.json"
        new_file.write_text(json.dumps(new_request))

        result = get_pending_requests(pending_dir, session_id)
        assert len(result) == 1
        assert result[0]["id"] == "perm_new"
        assert not old_file.exists()

    def test_sending_flag_is_ignored(self, tmp_path):
        """Test that .sending flag file is not included."""
        pending_dir = tmp_path / "pending"
        session_id = "test-session"
        session_dir = pending_dir / session_id
        session_dir.mkdir(parents=True)

        # Create .sending flag
        sending_flag = session_dir / ".sending"
        sending_flag.write_text("")

        # Create a valid request
        request_data = {
            "id": "perm_abc",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "request": {"tool": "Bash"}
        }
        request_file = session_dir / "perm_abc.json"
        request_file.write_text(json.dumps(request_data))

        result = get_pending_requests(pending_dir, session_id)
        assert len(result) == 1
        # .sending should still exist (not deleted by get_pending_requests)
        assert sending_flag.exists()

    def test_multiple_recent_requests(self, tmp_path):
        """Test collecting multiple recent requests."""
        pending_dir = tmp_path / "pending"
        session_id = "test-session"
        session_dir = pending_dir / session_id
        session_dir.mkdir(parents=True)

        for i in range(3):
            request_data = {
                "id": f"perm_{i}",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "request": {"tool": "Bash", "command": f"cmd{i}"}
            }
            (session_dir / f"perm_{i}.json").write_text(json.dumps(request_data))

        result = get_pending_requests(pending_dir, session_id)
        assert len(result) == 3


class TestBuildRequestDetails:
    """Tests for build_request_details function."""

    def test_bash_command_with_description(self):
        """Test Bash tool details formatting."""
        req = {
            "request": {
                "tool": "Bash",
                "command": "ls -la",
                "description": "List files"
            }
        }
        result = build_request_details(req)
        assert "Command: ls -la" in result
        assert "Description: List files" in result

    def test_bash_command_only(self):
        """Test Bash tool with only command."""
        req = {
            "request": {
                "tool": "Bash",
                "command": "git status"
            }
        }
        result = build_request_details(req)
        assert result == "Command: git status"

    def test_write_tool(self):
        """Test Write tool details formatting."""
        req = {
            "request": {
                "tool": "Write",
                "file_path": "/tmp/test.py"
            }
        }
        result = build_request_details(req)
        assert result == "File: /tmp/test.py"

    def test_edit_tool(self):
        """Test Edit tool details formatting."""
        req = {
            "request": {
                "tool": "Edit",
                "file_path": "/home/user/code.py"
            }
        }
        result = build_request_details(req)
        assert result == "File: /home/user/code.py"

    def test_read_tool(self):
        """Test Read tool details formatting."""
        req = {
            "request": {
                "tool": "Read",
                "file_path": "/etc/config"
            }
        }
        result = build_request_details(req)
        assert result == "File: /etc/config"

    def test_unknown_tool(self):
        """Test unknown tool returns empty string."""
        req = {
            "request": {
                "tool": "UnknownTool"
            }
        }
        result = build_request_details(req)
        assert result == ""

    def test_empty_request(self):
        """Test empty request data."""
        req = {"request": {}}
        result = build_request_details(req)
        assert result == ""


class TestCleanupPending:
    """Tests for cleanup_pending function."""

    def test_cleanup_removes_directory(self, tmp_path):
        """Test that cleanup removes the entire session directory."""
        pending_dir = tmp_path / "pending"
        session_id = "test-session"
        session_dir = pending_dir / session_id
        session_dir.mkdir(parents=True)

        # Create some files
        (session_dir / "file1.json").write_text("{}")
        (session_dir / "file2.json").write_text("{}")

        cleanup_pending(pending_dir, session_id)

        assert not session_dir.exists()

    def test_cleanup_nonexistent_directory(self, tmp_path):
        """Test that cleanup handles non-existent directory gracefully."""
        pending_dir = tmp_path / "pending"
        session_id = "nonexistent"

        # Should not raise
        cleanup_pending(pending_dir, session_id)

    def test_cleanup_removes_all_files(self, tmp_path):
        """Test that all files in directory are removed."""
        pending_dir = tmp_path / "pending"
        session_id = "test-session"
        session_dir = pending_dir / session_id
        session_dir.mkdir(parents=True)

        files = ["req1.json", "req2.json", ".sending", "other.txt"]
        for f in files:
            (session_dir / f).write_text("content")

        cleanup_pending(pending_dir, session_id)

        assert not session_dir.exists()
