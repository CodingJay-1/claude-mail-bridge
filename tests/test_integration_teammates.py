"""Integration tests for full teammates mail list flow."""
import asyncio
import os
import pytest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from datetime import datetime, timezone

from claude_remote_control.config import Config, EmailConfig
from claude_remote_control.state import StateManager
from claude_remote_control.daemon import Daemon
from claude_remote_control.teammates_conversation import TeammatesConversation


@pytest.fixture
def teammates_config(tmp_path):
    """Fixture providing a config with teammates_mail_list."""
    return Config(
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
        teammates_mail_list=["alice@example.com", "bob@example.com"]
    )


@pytest.mark.integration
def test_teammates_full_flow_send_email(teammates_config, tmp_path):
    """Test full teammates email flow - sending email to teammate."""
    # Save original environment
    old_tmux = os.environ.get("TMUX")
    old_beartype = os.environ.get("BEARTYPE_IS_COLOR")

    try:
        # Set TMUX env var and clear beartype env var
        os.environ["TMUX"] = "/tmp/tmux-123"
        if "BEARTYPE_IS_COLOR" in os.environ:
            del os.environ["BEARTYPE_IS_COLOR"]

        with patch('claude_remote_control.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_remote_control.assets.mcps.email_system.mcp.load_config') as mock_load_config:
                mock_load_config.return_value = teammates_config

                # Mock tmux controller
                with patch('claude_remote_control.assets.mcps.email_system.mcp.TmuxController') as mock_tmux:
                    mock_tmux.return_value.get_current_session.return_value = "session_123"

                    # Mock EmailSender initialization to prevent real connections
                    mock_email_sender_instance = Mock()
                    mock_email_sender_instance.send_email.return_value = "<msg123@test.com>"

                    with patch('claude_remote_control.assets.mcps.email_system.mcp.EmailSender', return_value=mock_email_sender_instance):
                        # Mock StateManager.save_teammates_conversation to avoid file I/O
                        mock_state_manager = Mock()
                        with patch('claude_remote_control.state.StateManager', return_value=mock_state_manager):
                            # Import after patches to avoid fastmcp issues
                            from claude_remote_control.assets.mcps.email_system.mcp import _send_teammates_email

                            ticket_id = asyncio.run(_send_teammates_email(
                                to="alice@example.com",
                                question="Test question"
                            ))

                            # Verify ticket_id format
                            assert ticket_id is not None
                            assert "ticket_" in ticket_id

                            # Verify EmailSender was called with correct parameters
                            assert mock_email_sender_instance.send_email.called
                            call_kwargs = mock_email_sender_instance.send_email.call_args.kwargs
                            assert call_kwargs.get('to') == "alice@example.com"

                            # Verify subject format
                            subject = call_kwargs.get('subject', '')
                            assert "[External CRC]" in subject
                            assert "test-machine" in subject
                            assert "session_123" in subject
                            assert ticket_id in subject

                            # Verify StateManager.save_teammates_conversation was called
                            assert mock_state_manager.save_teammates_conversation.called
                            conv_arg = mock_state_manager.save_teammates_conversation.call_args.args[0]
                            assert conv_arg.sender == "alice@example.com"
                            assert conv_arg.session_id == "session_123"
                            assert conv_arg.status == "pending"
    finally:
        # Restore original environment
        if old_tmux is None:
            os.environ.pop("TMUX", None)
        else:
            os.environ["TMUX"] = old_tmux
        if old_beartype is None:
            os.environ.pop("BEARTYPE_IS_COLOR", None)
        else:
            os.environ["BEARTYPE_IS_COLOR"] = old_beartype


@pytest.mark.integration
def test_teammates_full_flow_validation_error():
    """Test that sending email to non-teammate raises ValueError."""
    # Setup config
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
        teammates_mail_list=["alice@example.com"]  # Only alice is allowed
    )

    # Save original environment
    old_tmux = os.environ.get("TMUX")
    old_beartype = os.environ.get("BEARTYPE_IS_COLOR")

    try:
        os.environ["TMUX"] = "/tmp/tmux-123"
        if "BEARTYPE_IS_COLOR" in os.environ:
            del os.environ["BEARTYPE_IS_COLOR"]

        with patch('claude_remote_control.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_remote_control.assets.mcps.email_system.mcp.load_config') as mock_load_config:
                mock_load_config.return_value = config

                with patch('claude_remote_control.assets.mcps.email_system.mcp.TmuxController'):
                    from claude_remote_control.assets.mcps.email_system.mcp import _send_teammates_email

                    # Should raise ValueError for non-teammate
                    with pytest.raises(ValueError, match="not in teammates_mail_list"):
                        asyncio.run(_send_teammates_email(
                            to="bob@example.com",  # Not in list
                            question="Test question"
                        ))
    finally:
        # Restore original environment
        if old_tmux is None:
            os.environ.pop("TMUX", None)
        else:
            os.environ["TMUX"] = old_tmux
        if old_beartype is None:
            os.environ.pop("BEARTYPE_IS_COLOR", None)
        else:
            os.environ["BEARTYPE_IS_COLOR"] = old_beartype


@pytest.mark.integration
def test_teammates_full_flow_daemon_reply_processing(teammates_config, tmp_path):
    """Test full flow: daemon processes teammate reply."""
    # Create a pending conversation
    state_manager = StateManager(tmp_path)
    ticket_id = "ticket_test123"
    conv = TeammatesConversation(
        ticket_id=ticket_id,
        session_id="session_456",
        email_thread_id="<original@test.com>",
        sender="alice@example.com",
        created_at=datetime.now(timezone.utc),
        status="pending"
    )
    state_manager.save_teammates_conversation(conv)

    # Mock daemon
    daemon = Daemon(teammates_config, tmp_path)

    # Simulate reply from teammate
    reply = {
        'from': 'alice@example.com',
        'subject': f'🙏 [External CRC] [test-machine] [tmux: session_456] Question#{ticket_id}',
        'body': 'Here is my answer',
        'message_num': 100,
        'message_id': '<reply@test.com>'
    }

    # Process of reply - mock mark_as_seen to avoid network connection
    with patch.object(daemon.email_receiver, 'mark_as_seen'):
        daemon._process_teammates_reply(reply)

    # Verify conversation was updated
    updated_conv = state_manager.load_teammates_conversation(ticket_id)
    assert updated_conv is not None
    assert updated_conv.status == "replied"
    assert updated_conv.replied_at is not None


@pytest.mark.integration
def test_teammates_full_flow_daemon_sender_validation(teammates_config, tmp_path):
    """Test daemon rejects replies from non-teammates."""
    # Create a pending conversation
    state_manager = StateManager(tmp_path)
    ticket_id = "ticket_test456"
    conv = TeammatesConversation(
        ticket_id=ticket_id,
        session_id="session_789",
        email_thread_id="<original@test.com>",
        sender="alice@example.com",  # Alice sent of original
        created_at=datetime.now(timezone.utc),
        status="pending"
    )
    state_manager.save_teammates_conversation(conv)

    # Mock daemon
    daemon = Daemon(teammates_config, tmp_path)

    # Simulate reply from non-teammate (charlie is not in teammates_mail_list)
    reply = {
        'from': 'charlie@example.com',
        'subject': f'🙏 [External CRC] [test-machine] [tmux: session_789] Question#{ticket_id}',
        'body': 'Fake reply',
        'message_num': 101,
        'message_id': '<fake@test.com>'
    }

    # Process of reply - mock mark_as_seen to avoid network connection
    with patch.object(daemon.email_receiver, 'mark_as_seen'):
        daemon._process_teammates_reply(reply)

    # Verify conversation was NOT updated
    updated_conv = state_manager.load_teammates_conversation(ticket_id)
    assert updated_conv is not None
    assert updated_conv.status == "pending"  # Still pending
    assert updated_conv.replied_at is None


@pytest.mark.integration
def test_teammates_full_flow_single_reply_limit(teammates_config, tmp_path):
    """Test that only one reply is allowed per conversation."""
    # Create a conversation that already has a reply
    state_manager = StateManager(tmp_path)
    ticket_id = "ticket_test789"
    conv = TeammatesConversation(
        ticket_id=ticket_id,
        session_id="session_abc",
        email_thread_id="<original@test.com>",
        sender="alice@example.com",
        created_at=datetime.now(timezone.utc),
        replied_at=datetime.now(timezone.utc),  # Already replied
        status="replied"
    )
    state_manager.save_teammates_conversation(conv)

    # Mock daemon
    daemon = Daemon(teammates_config, tmp_path)

    # Mock email_sender.send_email method to capture the call
    mock_send_email = Mock()
    daemon.email_sender.send_email = mock_send_email

    # Simulate second reply
    reply = {
        'from': 'alice@example.com',
        'subject': f'🙏 [External CRC] [test-machine] [tmux: session_abc] Question#{ticket_id}',
        'body': 'Second reply',
        'message_num': 102,
        'message_id': '<second@test.com>'
    }

    # Process of reply - mock mark_as_seen to avoid network connection
    with patch.object(daemon.email_receiver, 'mark_as_seen'):
        daemon._process_teammates_reply(reply)

    # Verify a notification email was sent
    assert mock_send_email.called
    call_kwargs = mock_send_email.call_args.kwargs
    assert call_kwargs.get('to') == 'alice@example.com'
    subject = call_kwargs.get('subject', '')
    assert '邮件已回复' in subject


@pytest.mark.integration
def test_teammates_full_flow_session_mismatch(teammates_config, tmp_path):
    """Test that replies with session mismatch are rejected."""
    # Create a conversation for session_123
    state_manager = StateManager(tmp_path)
    ticket_id = "ticket_session_mismatch"
    conv = TeammatesConversation(
        ticket_id=ticket_id,
        session_id="session_123",  # Original session
        email_thread_id="<original@test.com>",
        sender="alice@example.com",
        created_at=datetime.now(timezone.utc),
        status="pending"
    )
    state_manager.save_teammates_conversation(conv)

    # Mock daemon
    daemon = Daemon(teammates_config, tmp_path)

    # Simulate reply with different session in subject (session_456)
    reply = {
        'from': 'alice@example.com',
        'subject': f'🙏 [External CRC] [test-machine] [tmux: session_456] Question#{ticket_id}',
        'body': 'Reply with wrong session',
        'message_num': 103,
        'message_id': '<wrong_session@test.com>'
    }

    # Process of reply - mock mark_as_seen to avoid network connection
    with patch.object(daemon.email_receiver, 'mark_as_seen'):
        daemon._process_teammates_reply(reply)

    # Verify conversation was NOT updated due to session mismatch
    updated_conv = state_manager.load_teammates_conversation(ticket_id)
    assert updated_conv is not None
    assert updated_conv.status == "pending"
    assert updated_conv.replied_at is None


@pytest.mark.integration
def test_teammates_full_flow_cleanup(teammates_config, tmp_path):
    """Test that old teammates conversations are cleaned up."""
    from datetime import timedelta

    # Create daemon with config
    daemon = Daemon(teammates_config, tmp_path)

    state_manager = StateManager(tmp_path)

    # Old replied conversation (older than 7 days)
    old_conv = TeammatesConversation(
        ticket_id="ticket_old",
        session_id="session_old",
        email_thread_id="<old@test.com>",
        sender="alice@example.com",
        created_at=datetime.now(timezone.utc) - timedelta(days=10),
        replied_at=datetime.now(timezone.utc) - timedelta(days=9),
        status="replied"
    )
    state_manager.save_teammates_conversation(old_conv)

    # Recent pending conversation
    recent_conv = TeammatesConversation(
        ticket_id="ticket_recent",
        session_id="session_recent",
        email_thread_id="<recent@test.com>",
        sender="alice@example.com",
        created_at=datetime.now(timezone.utc),
        status="pending"
    )
    state_manager.save_teammates_conversation(recent_conv)

    # Run cleanup
    daemon._cleanup_old_teammates_conversations()

    # Verify old conversation was cleaned up
    assert state_manager.load_teammates_conversation("ticket_old") is None

    # Verify recent conversation is still there
    assert state_manager.load_teammates_conversation("ticket_recent") is not None
