"""Tests for MCP email_system functionality."""
import asyncio
import pytest
from unittest.mock import Mock, patch, AsyncMock


def test_mail_user_and_wait_requires_init_skill_invoked():
    """Test that mail_user_and_wait raises RuntimeError when _init_skill_invoked is False."""
    # Access the underlying function from the FastMCP FunctionTool
    from claude_mail_bridge.assets.mcps.email_system.mcp import mail_user_and_wait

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

    assert "REQUIRES /claude-mail-bridge-init to be invoked first" in str(exc_info.value)


def test_mail_user_and_wait_with_init_skill_invoked_true():
    """Test that mail_user_and_wait proceeds when _init_skill_invoked is True."""
    import os
    from claude_mail_bridge.config import Config, EmailConfig
    from claude_mail_bridge.assets.mcps.email_system.mcp import mail_user_and_wait

    # Set the environment variable for password
    os.environ["CMB_SMTP_PASSWORD"] = "testpass"

    # Access the wrapped function
    wrapped_func = mail_user_and_wait.fn

    # Mock all the dependencies
    with patch('claude_mail_bridge.assets.mcps.email_system.mcp.os.environ.get') as mock_env:
        mock_env.return_value = "1"  # Simulate being in tmux

        with patch('claude_mail_bridge.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_mail_bridge.assets.mcps.email_system.mcp.load_config') as mock_config:
                config = Config(
                    email=EmailConfig(
                        smtp_host="smtp.example.com",
                        smtp_port=587,
                        imap_host="imap.example.com",
                        imap_port=993,
                        user="user@example.com"
                    ),
                    receiver_email="receiver@example.com",
                    machine_name="test-machine"
                )
                mock_config.return_value = config

                with patch('claude_mail_bridge.assets.mcps.email_system.mcp.TmuxController'):
                    with patch('claude_mail_bridge.assets.mcps.email_system.mcp.EmailSender'):
                        with patch('claude_mail_bridge.assets.mcps.email_system.mcp.EmailReceiver') as mock_receiver:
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
                            assert "REQUIRES /claude-mail-bridge-init" not in str(exc_info.value)


def test_mail_teammates_init_not_invoked():
    """Test that mail_teammates raises RuntimeError when _init_skill_invoked is False."""
    # Access the underlying function from the FastMCP FunctionTool
    from claude_mail_bridge.assets.mcps.email_system.mcp import mail_teammates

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

    assert "REQUIRES /claude-mail-bridge-init to be invoked first" in str(exc_info.value)


def test_mail_teammates_with_init_skill_invoked_true():
    """Test that mail_teammates proceeds when _init_skill_invoked is True."""
    import os
    from claude_mail_bridge.config import Config, EmailConfig
    from claude_mail_bridge.assets.mcps.email_system.mcp import mail_teammates

    # Set the environment variable for password
    os.environ["CMB_SMTP_PASSWORD"] = "testpass"

    # Access the wrapped function
    wrapped_func = mail_teammates.fn

    # Mock all the dependencies
    with patch('claude_mail_bridge.assets.mcps.email_system.mcp.os.environ.get') as mock_env:
        mock_env.return_value = "1"  # Simulate being in tmux

        with patch('claude_mail_bridge.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_mail_bridge.assets.mcps.email_system.mcp.load_config') as mock_config:
                config = Config(
                    email=EmailConfig(
                        smtp_host="smtp.example.com",
                        smtp_port=587,
                        imap_host="imap.example.com",
                        imap_port=993,
                        user="user@example.com"
                    ),
                    receiver_email="receiver@example.com",
                    receiver_alias="sender",
                    machine_name="test-machine",
                    teammates_mail_list=["teammate@example.com"]
                )
                mock_config.return_value = config

                with patch('claude_mail_bridge.assets.mcps.email_system.mcp.TmuxController'):
                    with patch('claude_mail_bridge.assets.mcps.email_system.mcp.EmailSender'):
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

                        # Should return structured dict with status and message
                        assert result["status"] == "success"
                        assert "Email sent to" in result["message"]
                        assert "teammate@example.com" in result["message"]


@pytest.mark.asyncio
async def test_mail_teammates_requires_team_rules_skill():
    """Test that mail_teammates requires _team_rules_skill_invoked=True"""
    from claude_mail_bridge.assets.mcps.email_system.mcp import mail_teammates

    # Access the wrapped function
    wrapped_func = mail_teammates.fn

    with pytest.raises(RuntimeError, match="REQUIRES /claude-mail-bridge-team_rules"):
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
    from claude_mail_bridge.assets.mcps.email_system.mcp import mail_teammates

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


def test_mail_user_and_wait_with_valid_attachment():
    """Test mail_user_and_wait with valid attachment."""
    import os
    import tempfile
    from pathlib import Path
    from claude_mail_bridge.config import Config, EmailConfig
    from claude_mail_bridge.assets.mcps.email_system.mcp import mail_user_and_wait

    # Set the environment variable for password
    os.environ["CMB_SMTP_PASSWORD"] = "testpass"

    wrapped_func = mail_user_and_wait.fn

    # Create a temporary file
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode='w') as f:
        f.write("test content")
        temp_path = f.name

    try:
        with patch('claude_mail_bridge.assets.mcps.email_system.mcp.os.environ.get') as mock_env:
            mock_env.return_value = "1"

            with patch('claude_mail_bridge.assets.mcps.email_system.mcp.get_config_path') as mock_path:
                mock_path.return_value.exists.return_value = True

                with patch('claude_mail_bridge.assets.mcps.email_system.mcp.load_config') as mock_config:
                    config = Config(
                        email=EmailConfig(
                            smtp_host="smtp.example.com",
                            smtp_port=587,
                            imap_host="imap.example.com",
                            imap_port=993,
                            user="user@example.com"
                        ),
                        receiver_email="receiver@example.com",
                        machine_name="test-machine"
                    )
                    mock_config.return_value = config

                    with patch('claude_mail_bridge.assets.mcps.email_system.mcp.TmuxController'):
                        with patch('claude_mail_bridge.assets.mcps.email_system.mcp.EmailSender') as mock_sender:
                            mock_sender.return_value.send_email.return_value = "<msg_id@test.com>"

                            with patch('claude_mail_bridge.assets.mcps.email_system.mcp.EmailReceiver') as mock_receiver:
                                mock_receiver.return_value.fetch_unread_replies = AsyncMock(return_value=[])

                                # Should timeout (no reply), but not raise validation error
                                with pytest.raises(TimeoutError):
                                    asyncio.run(wrapped_func(
                                        _init_skill_invoked=True,
                                        subject="Test",
                                        background="Test",
                                        content="Test",
                                        type="question",
                                        timeout_minutes=0,
                                        attachments=[temp_path]
                                    ))

                                # Verify send_email was called with attachments
                                call_args = mock_sender.return_value.send_email.call_args
                                assert call_args[1]['attachments'] == [temp_path]
    finally:
        Path(temp_path).unlink()


def test_mail_user_and_wait_with_invalid_attachment_raises_value_error():
    """Test mail_user_and_wait with invalid attachment raises ValueError."""
    import os
    from claude_mail_bridge.config import Config, EmailConfig
    from claude_mail_bridge.assets.mcps.email_system.mcp import mail_user_and_wait

    # Set the environment variable for password
    os.environ["CMB_SMTP_PASSWORD"] = "testpass"

    wrapped_func = mail_user_and_wait.fn

    with patch('claude_mail_bridge.assets.mcps.email_system.mcp.os.environ.get') as mock_env:
        mock_env.return_value = "1"

        with patch('claude_mail_bridge.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_mail_bridge.assets.mcps.email_system.mcp.load_config') as mock_config:
                config = Config(
                    email=EmailConfig(
                        smtp_host="smtp.example.com",
                        smtp_port=587,
                        imap_host="imap.example.com",
                        imap_port=993,
                        user="user@example.com"
                    ),
                    receiver_email="receiver@example.com"
                )
                mock_config.return_value = config

                with patch('claude_mail_bridge.assets.mcps.email_system.mcp.TmuxController'):
                    # Non-existent file should raise ValueError
                    with pytest.raises(ValueError) as exc_info:
                        asyncio.run(wrapped_func(
                            _init_skill_invoked=True,
                            subject="Test",
                            background="Test",
                            content="Test",
                            type="question",
                            timeout_minutes=0,
                            attachments=["/nonexistent/file.txt"]
                        ))

                    assert "validation failed" in str(exc_info.value).lower()


def test_mail_teammates_with_valid_attachment():
    """Test mail_teammates with valid attachment."""
    import os
    import tempfile
    from pathlib import Path
    from claude_mail_bridge.config import Config, EmailConfig
    from claude_mail_bridge.assets.mcps.email_system.mcp import mail_teammates

    # Set the environment variable for password
    os.environ["CMB_SMTP_PASSWORD"] = "testpass"

    wrapped_func = mail_teammates.fn

    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode='w') as f:
        f.write("test content")
        temp_path = f.name

    try:
        with patch('claude_mail_bridge.assets.mcps.email_system.mcp.os.environ.get') as mock_env:
            mock_env.return_value = "1"

            with patch('claude_mail_bridge.assets.mcps.email_system.mcp.get_config_path') as mock_path:
                mock_path.return_value.exists.return_value = True

                with patch('claude_mail_bridge.assets.mcps.email_system.mcp.load_config') as mock_config:
                    config = Config(
                        email=EmailConfig(
                            smtp_host="smtp.example.com",
                            smtp_port=587,
                            imap_host="imap.example.com",
                            imap_port=993,
                            user="user@example.com"
                        ),
                        receiver_email="receiver@example.com",
                        receiver_alias="Test User",
                        teammates_mail_list=[{"email": "teammate@example.com", "alias": "Teammate"}]
                    )
                    mock_config.return_value = config

                    with patch('claude_mail_bridge.assets.mcps.email_system.mcp.TmuxController'):
                        with patch('claude_mail_bridge.assets.mcps.email_system.mcp.EmailSender') as mock_sender:
                            mock_sender.return_value.send_email.return_value = "<msg_id@test.com>"

                            result = asyncio.run(wrapped_func(
                                _init_skill_invoked=True,
                                _team_rules_skill_invoked=True,
                                _user_check_and_approved=True,
                                to="teammate@example.com",
                                subject="Test",
                                background="Test",
                                content="Test",
                                type="question",
                                attachments=[temp_path]
                            ))

                            # Verify send_email was called with attachments
                            call_args = mock_sender.return_value.send_email.call_args
                            assert call_args[1]['attachments'] == [temp_path]
                            # Should return structured dict with status and message
                            assert result["status"] == "success"
                            assert "Email sent" in result["message"]
    finally:
        Path(temp_path).unlink()
