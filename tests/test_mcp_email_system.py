"""Tests for MCP email_system functionality."""
import asyncio
import pytest
from unittest.mock import Mock, patch, AsyncMock


def test_mail_user_and_wait_requires_init_skill_invoked():
    """Test that mail_user_and_wait raises RuntimeError when _init_skill_invoked is False."""
    # Access the underlying function from the FastMCP FunctionTool
    from claude_remote_control.assets.mcps.email_system.mcp import mail_user_and_wait

    # The wrapped function is available at mail_user_and_wait.fn
    wrapped_func = mail_user_and_wait.fn

    # Should raise RuntimeError when _init_skill_invoked=False
    with pytest.raises(RuntimeError) as exc_info:
        asyncio.run(wrapped_func(
            _init_skill_invoked=False,
            subject="Test subject",
            background="Test background",
            content="Test content",
            type="question"
        ))

    assert "REQUIRES /claude-remote-control-init to be invoked first" in str(exc_info.value)


def test_mail_user_and_wait_with_init_skill_invoked_true():
    """Test that mail_user_and_wait proceeds when _init_skill_invoked is True."""
    from claude_remote_control.config import Config, EmailConfig
    from claude_remote_control.assets.mcps.email_system.mcp import mail_user_and_wait

    # Access the wrapped function
    wrapped_func = mail_user_and_wait.fn

    # Mock all the dependencies
    with patch('claude_remote_control.assets.mcps.email_system.mcp.os.environ.get') as mock_env:
        mock_env.return_value = "1"  # Simulate being in tmux

        with patch('claude_remote_control.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_remote_control.assets.mcps.email_system.mcp.load_config') as mock_config:
                config = Config(
                    email=EmailConfig(
                        smtp_host="smtp.example.com",
                        smtp_port=587,
                        imap_host="imap.example.com",
                        imap_port=993,
                        user="user@example.com",
                        password="testpass"
                    ),
                    receiver_email="receiver@example.com",
                    machine_name="test-machine"
                )
                mock_config.return_value = config

                with patch('claude_remote_control.assets.mcps.email_system.mcp.TmuxController'):
                    with patch('claude_remote_control.assets.mcps.email_system.mcp.EmailSender'):
                        with patch('claude_remote_control.assets.mcps.email_system.mcp.EmailReceiver') as mock_receiver:
                            # Mock the async methods
                            mock_receiver.return_value.fetch_unread_replies = AsyncMock(return_value=[])
                            mock_receiver.return_value.mark_as_seen = AsyncMock()

                            # Should raise TimeoutError (no replies), but NOT RuntimeError about init skill
                            with pytest.raises(TimeoutError) as exc_info:
                                asyncio.run(wrapped_func(
                                    _init_skill_invoked=True,
                                    subject="Test subject",
                                    background="Test background",
                                    content="Test content",
                                    type="question",
                                    timeout_minutes=0  # Short timeout
                                ))

                            # Should NOT raise RuntimeError about init skill
                            assert "REQUIRES /claude-remote-control-init" not in str(exc_info.value)


def test_mail_teammates_init_not_invoked():
    """Test that mail_teammates raises RuntimeError when _init_skill_invoked is False."""
    # Access the underlying function from the FastMCP FunctionTool
    from claude_remote_control.assets.mcps.email_system.mcp import mail_teammates

    # The wrapped function is available at mail_teammates.fn
    wrapped_func = mail_teammates.fn

    # Should raise RuntimeError when _init_skill_invoked=False
    with pytest.raises(RuntimeError) as exc_info:
        asyncio.run(wrapped_func(
            _init_skill_invoked=False,
            _team_rules_skill_invoked=True,
            _user_check_and_approved=True,
            to="test@example.com",
            subject="Test subject",
            background="Test background",
            content="Test content",
            type="question"
        ))

    assert "REQUIRES /claude-remote-control-init to be invoked first" in str(exc_info.value)


def test_mail_teammates_with_init_skill_invoked_true():
    """Test that mail_teammates proceeds when _init_skill_invoked is True."""
    from claude_remote_control.config import Config, EmailConfig
    from claude_remote_control.assets.mcps.email_system.mcp import mail_teammates

    # Access the wrapped function
    wrapped_func = mail_teammates.fn

    # Mock all the dependencies
    with patch('claude_remote_control.assets.mcps.email_system.mcp.os.environ.get') as mock_env:
        mock_env.return_value = "1"  # Simulate being in tmux

        with patch('claude_remote_control.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_remote_control.assets.mcps.email_system.mcp.load_config') as mock_config:
                config = Config(
                    email=EmailConfig(
                        smtp_host="smtp.example.com",
                        smtp_port=587,
                        imap_host="imap.example.com",
                        imap_port=993,
                        user="user@example.com",
                        password="testpass"
                    ),
                    receiver_email="receiver@example.com",
                    receiver_alias="sender",
                    machine_name="test-machine",
                    teammates_mail_list=["teammate@example.com"]
                )
                mock_config.return_value = config

                with patch('claude_remote_control.assets.mcps.email_system.mcp.TmuxController'):
                    with patch('claude_remote_control.assets.mcps.email_system.mcp.EmailSender'):
                        # Should succeed (not raise RuntimeError about init skill)
                        result = asyncio.run(wrapped_func(
                            _init_skill_invoked=True,
                            _team_rules_skill_invoked=True,
                            _user_check_and_approved=True,
                            to="teammate@example.com",
                            subject="Test subject",
                            background="Test background",
                            content="Test content",
                            type="question"
                        ))

                        # Should return success message, not raise RuntimeError
                        assert "Email sent to" in result
                        assert "teammate@example.com" in result


@pytest.mark.asyncio
async def test_mail_teammates_requires_team_rules_skill():
    """Test that mail_teammates requires _team_rules_skill_invoked=True"""
    from claude_remote_control.assets.mcps.email_system.mcp import mail_teammates

    # Access the wrapped function
    wrapped_func = mail_teammates.fn

    with pytest.raises(RuntimeError, match="REQUIRES /claude-remote-control-team_rules"):
        await wrapped_func(
            _init_skill_invoked=True,
            _team_rules_skill_invoked=False,
            _user_check_and_approved=False,
            to="test@example.com",
            subject="Test",
            background="Test background",
            content="Test content",
            type="question"
        )


@pytest.mark.asyncio
async def test_mail_teammates_requires_user_approval():
    """Test that mail_teammates requires _user_check_and_approved=True"""
    from claude_remote_control.assets.mcps.email_system.mcp import mail_teammates

    # Access the wrapped function
    wrapped_func = mail_teammates.fn

    with pytest.raises(RuntimeError, match="explicit user approval"):
        await wrapped_func(
            _init_skill_invoked=True,
            _team_rules_skill_invoked=True,
            _user_check_and_approved=False,
            to="test@example.com",
            subject="Test",
            background="Test background",
            content="Test content",
            type="question"
        )
