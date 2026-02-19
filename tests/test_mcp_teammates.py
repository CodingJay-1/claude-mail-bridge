"""Tests for MCP teammates functionality."""
import asyncio
import pytest
from unittest.mock import Mock, patch, AsyncMock


def test_mcp_ask_teammates_and_wait():
    """Test ask_teammates_and_wait function exists and can be called."""
    from unittest.mock import Mock, patch, AsyncMock
    from claude_remote_control.assets.mcps.email_system.mcp import ask_teammates_and_wait
    from claude_remote_control.config import Config, EmailConfig

    with patch('os.environ.get', return_value='tmux_test'):
        with patch('claude_remote_control.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_remote_control.assets.mcps.email_system.mcp.load_config') as mock_config:
                mock_config.return_value = Config(
                    email=EmailConfig(
                        smtp_host="smtp.example.com",
                        smtp_port=587,
                        imap_host="imap.example.com",
                        imap_port=993,
                        user="test@example.com",
                        password="testpass"
                    ),
                    receiver_email="user@example.com",
                    machine_name="test-machine",
                    teammates_mail_list=["test@example.com"]
                )

                # Mock tmux controller
                with patch('claude_remote_control.assets.mcps.email_system.mcp.TmuxController') as mock_tmux:
                    mock_tmux.return_value.get_current_session.return_value = "test-session"

                    # This test just verifies the function exists and can be imported
                    # Actual async testing would require more complex setup
                    assert ask_teammates_and_wait is not None


def test_mcp_ask_teammates():
    """Test ask_teammates function exists and can be called (non-blocking)."""
    from unittest.mock import Mock, patch, AsyncMock
    from claude_remote_control.assets.mcps.email_system.mcp import _send_teammates_email, ask_teammates
    from claude_remote_control.config import Config, EmailConfig

    # First, verify the MCP tool is decorated
    assert ask_teammates is not None

    # Test the underlying implementation
    with patch('os.environ.get', return_value='tmux_test'):
        with patch('claude_remote_control.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_remote_control.assets.mcps.email_system.mcp.load_config') as mock_config:
                mock_config.return_value = Config(
                    email=EmailConfig(
                        smtp_host="smtp.example.com",
                        smtp_port=587,
                        imap_host="imap.example.com",
                        imap_port=993,
                        user="test@example.com",
                        password="testpass"
                    ),
                    receiver_email="user@example.com",
                    machine_name="test-machine",
                    teammates_mail_list=["test@example.com"]
                )

                # Mock tmux controller
                with patch('claude_remote_control.assets.mcps.email_system.mcp.TmuxController') as mock_tmux:
                    mock_tmux.return_value.get_current_session.return_value = "test-session"

                    # Mock EmailSender.send_email
                    with patch('claude_remote_control.assets.mcps.email_system.mcp.EmailSender.send_email') as mock_send:
                        mock_send.return_value = "<test@example.com>"

                        # Mock StateManager (imported inside the function)
                        with patch('claude_remote_control.state.StateManager') as mock_state_mgr:
                            result = asyncio.run(_send_teammates_email(
                                to="test@example.com",
                                question="Test question"
                            ))

                            # Should return immediately (non-blocking)
                            assert result is not None
                            # Should have saved conversation
                            assert mock_state_mgr.return_value.save_teammates_conversation.called
                            # Verify send was called
                            assert mock_send.called


def test_mcp_check_teammates_mail():
    """Test check_teammates_mail function exists and can be called."""
    from unittest.mock import Mock, patch, AsyncMock
    from claude_remote_control.assets.mcps.email_system.mcp import _check_teammates_mail, check_teammates_mail
    from claude_remote_control.config import Config, EmailConfig

    # First, verify the MCP tool is decorated
    assert check_teammates_mail is not None

    # Test the underlying implementation
    with patch('os.environ.get', return_value='tmux_test'):
        with patch('claude_remote_control.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_remote_control.assets.mcps.email_system.mcp.load_config') as mock_config:
                mock_config.return_value = Config(
                    email=EmailConfig(
                        smtp_host="smtp.example.com",
                        smtp_port=587,
                        imap_host="imap.example.com",
                        imap_port=993,
                        user="test@example.com",
                        password="testpass"
                    ),
                    receiver_email="user@example.com",
                    machine_name="test-machine",
                    teammates_mail_list=["alice@example.com"]
                )

                # Mock tmux controller
                with patch('claude_remote_control.assets.mcps.email_system.mcp.TmuxController') as mock_tmux:
                    mock_tmux.return_value.get_current_session.return_value = "test-session"

                    # Mock StateManager and empty conversations
                    with patch('claude_remote_control.state.StateManager') as mock_sm:
                        mock_sm.return_value.teammates_conversations_path.glob.return_value = []

                        result = asyncio.run(_check_teammates_mail())

                        assert result['count'] == 0
                        assert result['replies'] == []
