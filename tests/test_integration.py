"""Integration tests for full workflow."""
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock
import pytest

from claude_remote_control.config import Config, EmailConfig
from claude_remote_control.state import StateManager, Session, PermissionRequest
from claude_remote_control.daemon import Daemon
from claude_remote_control.danger import is_dangerous_command


@pytest.fixture
def mock_email_config():
    """Fixture providing a mock email configuration for testing."""
    with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
        return EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com"
        )


def test_full_permission_flow():
    """Test complete permission approval flow."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Setup
        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = Config(
                email=EmailConfig(
                    smtp_host="smtp.test.com",
                    smtp_port=465,
                    imap_host="imap.test.com",
                    imap_port=993,
                    user="test@test.com"
                ),
                receiver_email="user@example.com"
            )

            state_manager = StateManager(Path(tmpdir))

            # Create session
            session = Session(
                id="session_001",
                status="active",
                project="test",
                branch="main",
                working_dir="/tmp/test",
                tmux_session="test-tmux",
                started_at=datetime.now(timezone.utc)
            )
            state_manager.save_session(session)

            # Create permission request
            request = PermissionRequest(
                id="perm_001",
                type="permission",
                status="pending",
                session_id="session_001",
                created_at=datetime.now(timezone.utc),
                expires_at=datetime.now(timezone.utc),
                screen_hash="abc123",
                request={"tool": "Bash", "command": "rm test.txt"}
            )
            state_manager.save_request(request)

            # Verify request can be loaded
            loaded = state_manager.load_request("perm_001")
            assert loaded is not None
            assert loaded.status == "pending"

            # Simulate approval
            loaded.status = "approved"
            state_manager.save_request(loaded)

            # Verify
            approved = state_manager.load_request("perm_001")
            assert approved.status == "approved"


def test_daemon_integration_with_state():
    """Test Daemon properly integrates with StateManager."""
    with tempfile.TemporaryDirectory() as tmpdir:
        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = Config(
                email=EmailConfig(
                    smtp_host="smtp.test.com",
                    smtp_port=465,
                    imap_host="imap.test.com",
                    imap_port=993,
                    user="test@test.com"
                ),
                receiver_email="user@example.com"
            )

            daemon = Daemon(config, Path(tmpdir))

            # Verify daemon has state manager
            assert daemon.state_manager is not None
            assert daemon.state_manager.base_path == Path(tmpdir)

            # Create a session through daemon's state manager
            session = Session(
                id="session_002",
                status="active",
                project="integration-test",
                branch="main",
                working_dir=tmpdir,
                tmux_session="test-tmux",
                started_at=datetime.now(timezone.utc)
            )
            daemon.state_manager.save_session(session)

            # Verify session can be retrieved
            loaded = daemon.state_manager.load_session("session_002")
            assert loaded is not None
            assert loaded.project == "integration-test"


def test_email_config_integration():
    """Test EmailConfig integration with EmailSender."""
    from claude_remote_control.email_service import EmailSender

    with tempfile.TemporaryDirectory() as tmpdir:
        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = Config(
                email=EmailConfig(
                    smtp_host="smtp.test.com",
                    smtp_port=465,
                    imap_host="imap.test.com",
                    imap_port=993,
                    user="test@test.com"
                ),
                receiver_email="user@example.com"
            )

            # Create daemon which has EmailSender
            daemon = Daemon(config, Path(tmpdir))

            # Verify EmailSender is properly initialized
            assert daemon.email_sender is not None
            assert daemon.email_sender.config.smtp_host == "smtp.test.com"
            assert daemon.email_sender.config.user == "test@test.com"


def test_config_from_dict_integration():
    """Test Config.from_dict creates proper EmailConfig."""
    with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'test_auth_code'}):
        config_data = {
            "crc_email": {
                "smtp_host": "smtp.qq.com",
                "smtp_port": 465,
                "imap_host": "imap.qq.com",
                "imap_port": 993,
                "user": "test@qq.com"
            },
            "receiver_email": "user@example.com",
            "poll_interval": 30
        }

        config = Config.from_dict(config_data)

        assert config.email.smtp_host == "smtp.qq.com"
        assert config.email.user == "test@qq.com"
        assert config.receiver_email == "user@example.com"
        assert config.poll_interval == 30


def test_session_persistence_integration():
    """Test session persistence across StateManager operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        state_manager = StateManager(Path(tmpdir))

        # Create session
        session = Session(
            id="persist_session",
            status="active",
            project="persistence-test",
            branch="develop",
            working_dir=tmpdir,
            tmux_session="persist-tmux",
            started_at=datetime(2025, 2, 13, 15, 0, 0, tzinfo=timezone.utc)
        )
        state_manager.save_session(session)

        # Load session
        loaded = state_manager.load_session("persist_session")
        assert loaded.id == "persist_session"
        assert loaded.status == "active"
        assert loaded.project == "persistence-test"
        assert loaded.branch == "develop"
        assert loaded.started_at == session.started_at


def test_permission_request_expiration():
    """Test permission request expiration logic."""
    with tempfile.TemporaryDirectory() as tmpdir:
        state_manager = StateManager(Path(tmpdir))

        # Create expired request
        expired_request = PermissionRequest(
            id="expired_perm",
            type="permission",
            status="pending",
            session_id="session_001",
            created_at=datetime(2025, 2, 13, 10, 0, 0, tzinfo=timezone.utc),
            expires_at=datetime(2025, 2, 13, 12, 0, 0, tzinfo=timezone.utc),
            screen_hash="hash1",
            request={"tool": "Bash", "command": "test"}
        )
        state_manager.save_request(expired_request)

        # Create active request
        future_request = PermissionRequest(
            id="future_perm",
            type="permission",
            status="pending",
            session_id="session_001",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime(2099, 12, 31, 23, 59, 59, tzinfo=timezone.utc),
            screen_hash="hash2",
            request={"tool": "Bash", "command": "test"}
        )
        state_manager.save_request(future_request)

        # Verify is_pending works correctly
        assert expired_request.is_pending() is False
        assert future_request.is_pending() is True


def test_dangerous_command_detection():
    """Test that dangerous commands are detected correctly."""
    # Test dangerous patterns
    assert is_dangerous_command("rm -rf /") is True
    assert is_dangerous_command("rm -rf ~") is True
    assert is_dangerous_command("echo test > /dev/null") is True
    assert is_dangerous_command("mkfs.ext4 /dev/sda1") is True
    assert is_dangerous_command("dd if=/dev/zero of=/dev/sda") is True

    # Test safe commands
    assert is_dangerous_command("git status") is False
    assert is_dangerous_command("ls -la") is False
    assert is_dangerous_command("echo hello") is False

    # Test edge cases
    assert is_dangerous_command("") is False
    assert is_dangerous_command(None) is False
    assert is_dangerous_command(123) is False


def test_dangerous_command_case_insensitive():
    """Test that dangerous command detection is case-insensitive."""
    assert is_dangerous_command("DD IF=/dev/zero") is True
    assert is_dangerous_command("MKFS /dev/sda1") is True


def test_dangerous_command_partial_match():
    """Test that dangerous patterns match substrings."""
    assert is_dangerous_command("sudo rm -rf /some/path") is True
    assert is_dangerous_command("rm -rf /tmp/test && echo done") is True
