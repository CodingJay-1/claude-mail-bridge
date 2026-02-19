"""Tests for MCP team_system functionality."""
import asyncio
import pytest
from unittest.mock import Mock, patch, AsyncMock


def test_team_system_add_to_teammates_permission_check():
    """Test that add_to_teammates validates caller permission."""
    from unittest.mock import Mock, patch
    from claude_remote_control.config import Config, EmailConfig

    with patch('claude_remote_control.assets.mcps.team_system.mcp.get_config_path') as mock_path:
        mock_path.return_value.exists.return_value = True

        with patch('claude_remote_control.assets.mcps.team_system.mcp.load_config') as mock_config:
            mock_config.return_value = Config(
                email=EmailConfig(
                    smtp_host="smtp.example.com",
                    smtp_port=587,
                    imap_host="imap.example.com",
                    imap_port=993,
                    user="user@example.com",
                    password="testpass"
                ),
                receiver_email="user@example.com",
                teammates_mail_list=["alice@example.com", "bob@example.com"]
            )

            # Import the implementation function after mocking
            from claude_remote_control.assets.mcps.team_system.mcp import _add_to_teammates

            # Should raise PermissionError for unauthorized caller
            with pytest.raises(PermissionError):
                asyncio.run(_add_to_teammates(
                    email="charlie@example.com",  # Not in teammates list
                    caller_email="charlie@example.com"  # Not in receiver
                ))


def test_team_system_add_to_teammates_success():
    """Test that add_to_teammates works for authorized caller."""
    from unittest.mock import Mock, patch, MagicMock
    from claude_remote_control.config import Config, EmailConfig

    with patch('claude_remote_control.assets.mcps.team_system.mcp.get_config_path') as mock_path:
        mock_path.return_value.exists.return_value = True

        with patch('claude_remote_control.assets.mcps.team_system.mcp.load_config') as mock_config:
            config = Config(
                email=EmailConfig(
                    smtp_host="smtp.example.com",
                    smtp_port=587,
                    imap_host="imap.example.com",
                    imap_port=993,
                    user="user@example.com",
                    password="testpass"
                ),
                receiver_email="user@example.com",
                teammates_mail_list=["alice@example.com", "bob@example.com"]
            )
            mock_config.return_value = config

            with patch('claude_remote_control.assets.mcps.team_system.mcp._save_config') as mock_save:
                from claude_remote_control.assets.mcps.team_system.mcp import _add_to_teammates

                result = asyncio.run(_add_to_teammates(
                    email="charlie@example.com",
                    caller_email="user@example.com"  # Authorized caller
                ))

                # Should succeed
                assert "added" in result.lower()
                assert "charlie@example.com" in result.lower()


def test_team_system_remove_from_teammates():
    """Test that remove_from_teammates works."""
    from unittest.mock import Mock, patch
    from claude_remote_control.config import Config, EmailConfig

    with patch('claude_remote_control.assets.mcps.team_system.mcp.get_config_path') as mock_path:
        mock_path.return_value.exists.return_value = True

        with patch('claude_remote_control.assets.mcps.team_system.mcp.load_config') as mock_config:
            config = Config(
                email=EmailConfig(
                    smtp_host="smtp.example.com",
                    smtp_port=587,
                    imap_host="imap.example.com",
                    imap_port=993,
                    user="user@example.com",
                    password="testpass"
                ),
                receiver_email="user@example.com",
                teammates_mail_list=["alice@example.com", "bob@example.com"]
            )
            mock_config.return_value = config

            with patch('claude_remote_control.assets.mcps.team_system.mcp._save_config') as mock_save:
                from claude_remote_control.assets.mcps.team_system.mcp import _remove_from_teammates

                result = asyncio.run(_remove_from_teammates(
                    email="alice@example.com",
                    caller_email="user@example.com"
                ))

                assert "removed" in result.lower()
                assert "alice@example.com" in result.lower()


def test_team_system_get_teammates_list():
    """Test that get_teammates_list returns the list."""
    from unittest.mock import Mock, patch
    from claude_remote_control.config import Config, EmailConfig

    with patch('claude_remote_control.assets.mcps.team_system.mcp.get_config_path') as mock_path:
        mock_path.return_value.exists.return_value = True

        with patch('claude_remote_control.assets.mcps.team_system.mcp.load_config') as mock_config:
            config = Config(
                email=EmailConfig(
                    smtp_host="smtp.example.com",
                    smtp_port=587,
                    imap_host="imap.example.com",
                    imap_port=993,
                    user="user@example.com",
                    password="testpass"
                ),
                receiver_email="user@example.com",
                teammates_mail_list=["alice@example.com", "bob@example.com"]
            )
            mock_config.return_value = config

            from claude_remote_control.assets.mcps.team_system.mcp import _get_teammates_list

            result = asyncio.run(_get_teammates_list())

            assert result == ["alice@example.com", "bob@example.com"]


def test_team_system_validate_caller():
    """Test _validate_caller function."""
    from unittest.mock import Mock, patch
    from claude_remote_control.config import Config, EmailConfig

    config = Config(
        email=EmailConfig(
            smtp_host="smtp.example.com",
            smtp_port=587,
            imap_host="imap.example.com",
            imap_port=993,
            user="user@example.com",
            password="testpass"
        ),
        receiver_email="user@example.com",
        teammates_mail_list=["alice@example.com", "bob@example.com"]
    )

    from claude_remote_control.assets.mcps.team_system.mcp import _validate_caller

    # Should return True for receiver
    assert _validate_caller("user@example.com", config) is True

    # Should return False for others
    assert _validate_caller("alice@example.com", config) is False


def test_team_system_is_local_call():
    """Test _is_local_call function."""
    from unittest.mock import patch
    from claude_remote_control.assets.mcps.team_system.mcp import _is_local_call

    with patch('os.environ.get', return_value="true"):
        assert _is_local_call() is True

    with patch('os.environ.get', return_value=""):
        assert _is_local_call() is False

    with patch('os.environ.get', return_value=None):
        assert _is_local_call() is False
