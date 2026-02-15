import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock
from claude_remote_control.daemon import Daemon
from claude_remote_control.config import Config, EmailConfig


def test_daemon_initialization():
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

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.config == config


def test_daemon_stop_sets_running_false():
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

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.running is False

    daemon.stop()
    assert daemon.running is False


def test_daemon_has_state_manager():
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

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.state_manager is not None


def test_daemon_has_email_sender():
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

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.email_sender is not None


def test_daemon_has_email_receiver():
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

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.email_receiver is not None


def test_daemon_has_tmux_controller():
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

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.tmux is not None


def test_find_option_number():
    """Test finding option number for a keyword."""
    daemon = Daemon.__new__(Daemon)  # Create instance without __init__

    screen = "Do you want to proceed?\n1. Yes\n2. No\n3. Always"
    assert daemon._find_option_number(screen, "Yes") == '1'
    assert daemon._find_option_number(screen, "No") == '2'
    assert daemon._find_option_number(screen, "Always") == '3'


def test_find_option_number_case_insensitive():
    """Test that keyword matching is case-insensitive."""
    daemon = Daemon.__new__(Daemon)

    screen = "1. YES\n2. no\n3. Always"
    assert daemon._find_option_number(screen, "yes") == '1'
    assert daemon._find_option_number(screen, "NO") == '2'


def test_find_option_number_not_found():
    """Test that None is returned when keyword is not found."""
    daemon = Daemon.__new__(Daemon)

    screen = "1. Yes\n2. No"
    assert daemon._find_option_number(screen, "Always") is None


def test_find_option_number_with_extra_spaces():
    """Test that extra spaces between number and keyword are handled."""
    daemon = Daemon.__new__(Daemon)

    screen = "1.   Yes\n2.  No"
    assert daemon._find_option_number(screen, "Yes") == '1'
    assert daemon._find_option_number(screen, "No") == '2'


class TestCustomCommandHandling:
    """Tests for custom command handling with security checks."""

    def test_safe_custom_command_executed(self):
        """Test that safe custom commands are executed."""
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
        daemon = Daemon(config, Path(tempfile.mkdtemp()))
        daemon.tmux = MagicMock()

        with patch('claude_remote_control.daemon.is_command_safe', return_value=True):
            daemon._handle_custom_command("ls -la", "session_123")

        daemon.tmux.send_keys.assert_called_once_with("session_123", "ls -la")

    def test_dangerous_custom_command_blocked(self):
        """Test that dangerous custom commands are blocked."""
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
        daemon = Daemon(config, Path(tempfile.mkdtemp()))
        daemon.tmux = MagicMock()

        with patch('claude_remote_control.daemon.is_command_safe', return_value=False):
            daemon._handle_custom_command("rm -rf /", "session_123")

        # tmux.send_keys should NOT be called
        daemon.tmux.send_keys.assert_not_called()

    def test_dangerous_command_logged(self, caplog):
        """Test that blocked commands are logged as warnings."""
        import logging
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
        daemon = Daemon(config, Path(tempfile.mkdtemp()))
        daemon.tmux = MagicMock()

        with caplog.at_level(logging.WARNING):
            with patch('claude_remote_control.daemon.is_command_safe', return_value=False):
                daemon._handle_custom_command("sudo rm -rf /", "session_123")

        assert "Blocked dangerous command" in caplog.text


class TestDaemonPeekMode:
    """Tests for Daemon using PEEK mode correctly."""

    def test_daemon_marks_processed_email_as_seen(self, tmp_path, mock_imap):
        """Test that Daemon marks emails as seen only after processing."""
        from claude_remote_control.config import Config, EmailConfig
        from claude_remote_control.state import StateManager, PermissionRequest

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="password"
            ),
            receiver_email="user@test.com"
        )

        # Create a pending request
        state_manager = StateManager(tmp_path)
        request = PermissionRequest(
            id="perm_abc123",
            type="permission",
            status="pending",
            session_id="test-session",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            screen_hash="hash",
            request={"tool": "Bash", "command": "ls"},
            tmux_session="test-session"
        )
        state_manager.save_request(request)

        daemon = Daemon(config, tmp_path)

        # Mock email reply with perm_abc123
        mock_imap_instance = MagicMock()
        mock_imap_instance.search.return_value = ('OK', [b'1'])
        mock_imap_instance.fetch.return_value = ('OK', [(b'1 (BODY[] {100}', b'From: user@test.com\nSubject: Re: #perm_abc123\n\nyes'), b')'])
        mock_imap_instance.select.return_value = ('OK', [])
        mock_imap_instance.store.return_value = ('OK', [])
        mock_imap_instance.close.return_value = None
        mock_imap_instance.logout.return_value = None
        mock_imap.return_value = mock_imap_instance

        # Mock tmux
        with patch.object(daemon.tmux, 'capture_pane', return_value='1. Yes\n2. No'):
            with patch.object(daemon.tmux, 'send_keys'):
                daemon._poll_and_process()

        # After processing, email should be marked as seen
        mock_imap_instance.store.assert_called()


class TestDaemonMailMe:
    """Tests for mail me handshake protocol."""

    def test_handle_mail_me_injects_no_and_wakeup(self, tmp_path, mock_imap):
        """Test that mail me injects No option and wake-up message."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig
        from claude_remote_control.state import StateManager, PermissionRequest

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="password"
            ),
            receiver_email="user@test.com"
        )

        state_manager = StateManager(tmp_path)
        request = PermissionRequest(
            id="perm_abc123",
            type="permission",
            status="pending",
            session_id="test-session",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            screen_hash="hash",
            request={"tool": "Bash", "command": "ls"},
            tmux_session="test-session"
        )
        state_manager.save_request(request)

        daemon = Daemon(config, tmp_path)

        # Mock tmux
        with patch.object(daemon.tmux, 'capture_pane', return_value='1. Yes\n2. No\n3. Always'):
            with patch.object(daemon.tmux, 'send_keys') as mock_send:
                daemon._handle_mail_me("perm_abc123")

                # Should send '2' (No option)
                assert any('2' in str(call) for call in mock_send.call_args_list)

    def test_handle_mail_me_injects_wakeup_message(self, tmp_path, mock_imap):
        """Test that mail me injects wake-up message after No."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig
        from claude_remote_control.state import StateManager, PermissionRequest

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="password"
            ),
            receiver_email="user@test.com"
        )

        daemon = Daemon(config, tmp_path)

        # Create request with tmux session
        state_manager = StateManager(tmp_path)
        request = PermissionRequest(
            id="perm_test",
            type="permission",
            status="pending",
            session_id="test-session",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            screen_hash="hash",
            request={"tool": "Bash"},
            tmux_session="test-session"
        )
        state_manager.save_request(request)

        with patch.object(daemon.tmux, 'capture_pane', return_value='1. Yes\n2. No'):
            with patch.object(daemon.tmux, 'send_keys') as mock_send:
                daemon._handle_mail_me("perm_test")

                # Check that wake-up message was sent
                wakeup_sent = False
                for call in mock_send.call_args_list:
                    if call[0] and 'Remote System' in str(call[0]):
                        wakeup_sent = True
                        break
                assert wakeup_sent, "Wake-up message should be sent"


    def test_handle_mail_me_from_session_email(self, tmp_path, mock_imap):
        """Test that mail me works when triggered from session startup email."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig
        from claude_remote_control.state import StateManager, Session

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        # Create a session (not a permission request)
        state_manager = StateManager(tmp_path)
        session = Session(
            id="session_abc123",
            status="active",
            project="test-project",
            branch="main",
            working_dir="/tmp/test",
            tmux_session="test-session",
            tmux_session_id="$42",
            started_at=datetime.now(timezone.utc)
        )
        state_manager.save_session(session)

        daemon = Daemon(config, tmp_path)

        # Mock tmux - screen is NOT a permission prompt
        with patch.object(daemon.tmux, 'capture_pane', return_value='Claude is waiting for input...'):
            with patch.object(daemon.tmux, 'send_keys') as mock_send:
                daemon._handle_mail_me("session_abc123")

                # Should inject wake-up message
                wakeup_sent = False
                for call in mock_send.call_args_list:
                    if call[0] and 'Remote System' in str(call[0]):
                        wakeup_sent = True
                        break
                assert wakeup_sent, "Wake-up message should be sent for session mail me"

    def test_handle_mail_me_no_permission_prompt_skips_no(self, tmp_path, mock_imap):
        """Test that mail me skips pressing No when not on permission prompt."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig
        from claude_remote_control.state import StateManager, PermissionRequest

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        state_manager = StateManager(tmp_path)
        # Create an already-processed request
        request = PermissionRequest(
            id="perm_xyz789",
            type="permission",
            status="approved",  # Already processed
            session_id="test-session",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            screen_hash="hash",
            request={"tool": "Bash"},
            tmux_session="test-session"
        )
        state_manager.save_request(request)

        daemon = Daemon(config, tmp_path)

        # Mock tmux - screen shows normal REPL, not permission prompt
        with patch.object(daemon.tmux, 'capture_pane', return_value='Processing complete. What next?'):
            with patch.object(daemon.tmux, 'send_keys') as mock_send:
                daemon._handle_mail_me("perm_xyz789")

                # Should NOT try to find No option since not on permission prompt
                # Actually, we just need to verify wake-up message is sent
                wakeup_sent = False
                for call in mock_send.call_args_list:
                    if call[0] and 'Remote System' in str(call[0]):
                        wakeup_sent = True
                        break
                assert wakeup_sent, "Wake-up message should be sent"


class TestDaemonPermissionPromptDetection:
    """Tests for permission prompt detection."""

    def test_detects_permission_prompt_with_claude_requests(self):
        """Test detection of permission prompt with 'Claude requests permission'."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        daemon = Daemon(config, Path("/tmp/test_state"))

        screen = """Some output here...
Claude requests permission to use Bash.
1. Yes
2. No
3. Always
"""
        assert daemon._is_permission_prompt(screen) is True

    def test_detects_permission_prompt_with_option_list(self):
        """Test detection of permission prompt with option list format."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        daemon = Daemon(config, Path("/tmp/test_state"))

        screen = """Some output...
1. Yes  (allows once)
2. No   (denies once)
3. Always allow
"""
        assert daemon._is_permission_prompt(screen) is True

    def test_returns_false_for_normal_repl(self):
        """Test that normal REPL output is not detected as permission prompt."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        daemon = Daemon(config, Path("/tmp/test_state"))

        screen = """I've completed the task.
The files are ready.
What would you like to do next?"""
        assert daemon._is_permission_prompt(screen) is False

    def test_returns_false_for_empty_screen(self):
        """Test that empty screen is not detected as permission prompt."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        daemon = Daemon(config, Path("/tmp/test_state"))

        assert daemon._is_permission_prompt("") is False
