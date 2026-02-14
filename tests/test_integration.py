"""Integration tests for full workflow."""
import json
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock
import pytest

from claude_remote_control.config import Config, EmailConfig
from claude_remote_control.state import StateManager, Session, PermissionRequest
from claude_remote_control.daemon import Daemon
from claude_remote_control.whitelist import is_whitelisted


@pytest.fixture
def mock_email_config():
    """Fixture providing a mock email configuration for testing."""
    return EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="test"
    )


def test_full_permission_flow():
    """Test complete permission approval flow."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Setup
        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="test"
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


def test_whitelist_integration():
    """Test whitelist filtering works correctly."""
    # Safe operations should pass
    assert is_whitelisted("Read", {"file_path": "/tmp/test.txt"})
    assert is_whitelisted("Glob", {"pattern": "*.py"})
    assert is_whitelisted("Bash", {"command": "git status"})
    assert is_whitelisted("Bash", {"command": "pytest tests/"})

    # Dangerous operations should not pass
    assert not is_whitelisted("Edit", {"file_path": "/tmp/test.txt"})
    assert not is_whitelisted("Bash", {"command": "rm -rf /"})
    assert not is_whitelisted("Bash", {"command": "git push"})


def test_daemon_integration_with_state():
    """Test Daemon properly integrates with StateManager."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="test"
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
        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="test"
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
    config_data = {
        "email": {
            "smtp_host": "smtp.qq.com",
            "smtp_port": 465,
            "imap_host": "imap.qq.com",
            "imap_port": 993,
            "user": "test@qq.com",
            "password": "test_auth_code"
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


class TestCustomCommandIntegration:
    """Integration tests for custom command flow."""

    def test_safe_command_end_to_end(self, tmp_path, mock_email_config):
        """Test that a safe command flows through the entire system."""
        # Create config
        config = Config(
            email=mock_email_config,
            machine_name="test-machine",
            receiver_email="admin@example.com",
            poll_interval=60
        )

        # Create daemon
        daemon = Daemon(config, tmp_path)

        # Mock email receiver to return a custom command reply
        mock_reply = {
            'from': 'admin@example.com',
            'subject': 'Re: [Claude] session_abc123',
            'body': 'git status',
            'in_reply_to': '<session_abc123@example.com>',
            'message_id': '<reply123@example.com>'
        }

        # Create a session file with all required fields
        session_file = tmp_path / "sessions" / "session_abc123.json"
        session_file.parent.mkdir(parents=True, exist_ok=True)
        session_file.write_text(json.dumps({
            "id": "session_abc123",
            "status": "active",
            "project": "test-project",
            "branch": "main",
            "working_dir": "/tmp/test",
            "tmux_session": "test-tmux",
            "tmux_session_id": "tmux_123",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "email_thread_id": "<session_abc123@example.com>"
        }))

        # Mock tmux
        daemon.tmux = MagicMock()

        with patch.object(daemon.email_receiver, 'fetch_unread_replies', return_value=[mock_reply]):
            daemon._poll_and_process()

        # Verify command was sent to tmux
        daemon.tmux.send_keys.assert_called_once_with("tmux_123", "git status")

    def test_dangerous_command_blocked_end_to_end(self, tmp_path, mock_email_config):
        """Test that a dangerous command is blocked at the daemon level."""
        config = Config(
            email=mock_email_config,
            machine_name="test-machine",
            receiver_email="admin@example.com",
            poll_interval=60
        )

        daemon = Daemon(config, tmp_path)

        mock_reply = {
            'from': 'admin@example.com',
            'subject': 'Re: [Claude] session_abc123',
            'body': 'rm -rf /',
            'in_reply_to': '<session_abc123@example.com>',
            'message_id': '<reply456@example.com>'
        }

        session_file = tmp_path / "sessions" / "session_abc123.json"
        session_file.parent.mkdir(parents=True, exist_ok=True)
        session_file.write_text(json.dumps({
            "id": "session_abc123",
            "status": "active",
            "project": "test-project",
            "branch": "main",
            "working_dir": "/tmp/test",
            "tmux_session": "test-tmux",
            "tmux_session_id": "tmux_123",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "email_thread_id": "<session_abc123@example.com>"
        }))

        daemon.tmux = MagicMock()

        with patch.object(daemon.email_receiver, 'fetch_unread_replies', return_value=[mock_reply]):
            daemon._poll_and_process()

        # Verify command was NOT sent to tmux
        daemon.tmux.send_keys.assert_not_called()
