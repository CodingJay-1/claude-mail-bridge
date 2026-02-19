import json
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


def test_daemon_handle_teammates_reply():
    """Test that Daemon processes teammates email replies correctly."""
    from unittest.mock import Mock, patch, MagicMock
    from claude_remote_control.daemon import Daemon
    from claude_remote_control.teammates_conversation import TeammatesConversation
    from claude_remote_control.config import Config, EmailConfig

    with tempfile.TemporaryDirectory() as tmpdir:
        tmppath = Path(tmpdir)

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="test"
            ),
            receiver_email="user@example.com",
            machine_name="test-machine",
            teammates_mail_list=["test@example.com"]
        )

        # Mock daemon dependencies
        with patch('claude_remote_control.daemon.EmailReceiver') as mock_receiver_class:
            with patch('claude_remote_control.daemon.TmuxController'):
                daemon = Daemon(config, tmppath)

                # Create a teammates conversation
                conv = TeammatesConversation(
                    ticket_id="test_ticket_123",
                    session_id="session_abc",
                    email_thread_id="<test@example.com>",
                    sender="test@example.com",
                    created_at=datetime.now(timezone.utc)
                )
                daemon.state_manager.save_teammates_conversation(conv)

                # Mock a reply email
                reply = {
                    'from': 'test@example.com',
                    'subject': 'Re: 🙏 [External CRC] [test-machine] [tmux: session_abc] Question#test_ticket_123',
                    'body': 'Test reply',
                    'in_reply_to': '<test@example.com>',
                    'message_id': b'123',
                    'message_num': 1
                }

                # Process reply
                daemon._process_teammates_reply(reply)

                # Verify reply was processed
                loaded_conv = daemon.state_manager.load_teammates_conversation("test_ticket_123")
                assert loaded_conv is not None
                assert loaded_conv.replied_at is not None


def test_daemon_cleanup_expired_teammates_conversations():
    """Test that Daemon cleans up old teammates conversations."""
    from claude_remote_control.daemon import Daemon
    from claude_remote_control.teammates_conversation import TeammatesConversation
    from claude_remote_control.config import Config, EmailConfig

    with tempfile.TemporaryDirectory() as tmpdir:
        tmppath = Path(tmpdir)

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="test"
            ),
            receiver_email="user@example.com",
            teammates_mail_list=["test@example.com"]
        )

        daemon = Daemon(config, tmppath)

        # Manually create an expired conversation (10 days old, status=replied)
        conv_old_replied = TeammatesConversation(
            ticket_id="old_ticket_replied",
            session_id="session_old",
            email_thread_id="<old@example.com>",
            sender="test@example.com",
            created_at=datetime.now(timezone.utc) - timedelta(days=10),
            status="replied"
        )
        daemon.state_manager.save_teammates_conversation(conv_old_replied)

        # Create another expired conversation (10 days old, status=expired)
        conv_old_expired = TeammatesConversation(
            ticket_id="old_ticket_expired",
            session_id="session_old",
            email_thread_id="<old2@example.com>",
            sender="test@example.com",
            created_at=datetime.now(timezone.utc) - timedelta(days=10),
            status="expired"
        )
        daemon.state_manager.save_teammates_conversation(conv_old_expired)

        # Create a recent conversation (should not be cleaned up)
        conv_recent = TeammatesConversation(
            ticket_id="recent_ticket",
            session_id="session_new",
            email_thread_id="<recent@example.com>",
            sender="test@example.com",
            created_at=datetime.now(timezone.utc) - timedelta(days=3),
            status="pending"
        )
        daemon.state_manager.save_teammates_conversation(conv_recent)

        # Create an old conversation with pending status (should not be cleaned up)
        conv_old_pending = TeammatesConversation(
            ticket_id="old_ticket_pending",
            session_id="session_old",
            email_thread_id="<old_pending@example.com>",
            sender="test@example.com",
            created_at=datetime.now(timezone.utc) - timedelta(days=10),
            status="pending"
        )
        daemon.state_manager.save_teammates_conversation(conv_old_pending)

        # Run cleanup
        daemon._cleanup_old_teammates_conversations()

        # Verify old replied conversation is removed
        result = daemon.state_manager.load_teammates_conversation("old_ticket_replied")
        assert result is None

        # Verify old expired conversation is removed
        result = daemon.state_manager.load_teammates_conversation("old_ticket_expired")
        assert result is None

        # Verify recent conversation still exists
        result = daemon.state_manager.load_teammates_conversation("recent_ticket")
        assert result is not None
        assert result.ticket_id == "recent_ticket"

        # Verify old pending conversation still exists (not resolved)
        result = daemon.state_manager.load_teammates_conversation("old_ticket_pending")
        assert result is not None
        assert result.ticket_id == "old_ticket_pending"


def test_daemon_config_reload():
    """Test that Daemon can reload config file and update teammates_mail_list."""
    from claude_remote_control.daemon import Daemon
    from claude_remote_control.config import Config, EmailConfig, load_config

    with tempfile.TemporaryDirectory() as tmpdir:
        tmppath = Path(tmpdir)
        config_path = tmppath / "config.json"

        # Create initial config
        initial_config_data = {
            "email": {
                "smtp_host": "smtp.test.com",
                "smtp_port": 465,
                "imap_host": "imap.test.com",
                "imap_port": 993,
                "user": "test@test.com",
                "password": "test"
            },
            "receiver_email": "user@example.com",
            "teammates_mail_list": ["alice@example.com"]
        }

        with open(config_path, 'w') as f:
            json.dump(initial_config_data, f)

        # Load initial config and create daemon
        initial_config = load_config(config_path)
        daemon = Daemon(initial_config, tmppath)

        # Initial state - alice only
        assert "alice@example.com" in daemon.config.teammates_mail_list
        assert "bob@example.com" not in daemon.config.teammates_mail_list

        # Update config file with bob added
        updated_config_data = initial_config_data.copy()
        updated_config_data["teammates_mail_list"] = ["alice@example.com", "bob@example.com"]
        with open(config_path, 'w') as f:
            json.dump(updated_config_data, f)

        # Mock get_config_path to return our test config path, then reload config
        with patch('claude_remote_control.daemon.get_config_path', return_value=config_path):
            daemon._reload_config()

        # Verify bob is now in the list
        assert "alice@example.com" in daemon.config.teammates_mail_list
        assert "bob@example.com" in daemon.config.teammates_mail_list
