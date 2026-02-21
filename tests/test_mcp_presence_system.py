"""Tests for presence_system MCP server."""
import pytest
from unittest.mock import Mock, patch, MagicMock
from claude_remote_control.assets.mcps.presence_system.mcp import get_presence, set_presence


class TestGetPresence:
    """Test get_presence function with and without init skill invoked."""

    @patch('claude_remote_control.assets.mcps.presence_system.mcp.PresenceManager')
    def test_get_presence_no_init_skill_invoked(self, mock_presence_manager):
        """Test that get_presence raises RuntimeError when _init_skill_invoked is False."""
        # Access the underlying function from the FastMCP FunctionTool
        wrapped_func = get_presence.fn

        # Setup mock
        mock_manager = Mock()
        mock_manager.get_mode.return_value = "online"
        mock_presence_manager.return_value = mock_manager

        # Call with _init_skill_invoked=False and expect RuntimeError
        with pytest.raises(RuntimeError, match="This tool REQUIRES /claude-remote-control-init to be invoked first."):
            wrapped_func(_init_skill_invoked=False)

        # Ensure get_mode was not called
        mock_manager.get_mode.assert_not_called()

    @patch('claude_remote_control.assets.mcps.presence_system.mcp.PresenceManager')
    def test_get_presence_with_init_skill_invoked(self, mock_presence_manager):
        """Test that get_presence returns correct status when _init_skill_invoked is True."""
        # Access the underlying function from the FastMCP FunctionTool
        wrapped_func = get_presence.fn

        # Setup mock
        mock_manager = Mock()
        mock_manager.get_mode.return_value = "online"
        mock_presence_manager.return_value = mock_manager

        # Call with _init_skill_invoked=True
        result = wrapped_func(_init_skill_invoked=True)

        # Verify result and that get_mode was called
        assert result == "online"
        mock_manager.get_mode.assert_called_once()


class TestSetPresence:
    """Test set_presence function with and without init skill invoked."""

    @patch('claude_remote_control.assets.mcps.presence_system.mcp.PresenceManager')
    def test_set_presence_no_init_skill_invoked(self, mock_presence_manager):
        """Test that set_presence raises RuntimeError when _init_skill_invoked is False."""
        # Access the underlying function from the FastMCP FunctionTool
        wrapped_func = set_presence.fn

        # Setup mock
        mock_manager = Mock()
        mock_presence_manager.return_value = mock_manager

        # Call with _init_skill_invoked=False and expect RuntimeError
        with pytest.raises(RuntimeError, match="This tool REQUIRES /claude-remote-control-init to be invoked first."):
            wrapped_func(_init_skill_invoked=False, mode="online")

        # Ensure set_mode was not called
        mock_manager.set_mode.assert_not_called()

    @patch('claude_remote_control.assets.mcps.presence_system.mcp.PresenceManager')
    def test_set_presence_with_init_skill_invoked(self, mock_presence_manager):
        """Test that set_presence works correctly when _init_skill_invoked is True."""
        # Access the underlying function from the FastMCP FunctionTool
        wrapped_func = set_presence.fn

        # Setup mock
        mock_manager = Mock()
        mock_manager.set_mode.return_value = None
        mock_presence_manager.return_value = mock_manager

        # Call with _init_skill_invoked=True
        result = wrapped_func(_init_skill_invoked=True, mode="away")

        # Verify result and that set_mode was called correctly
        assert result == "presence set to away"
        mock_manager.set_mode.assert_called_once_with("away")