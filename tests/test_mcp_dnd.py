"""Tests for set_dnd_mode MCP tool."""
import pytest
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import tempfile
import shutil
from unittest.mock import Mock, patch

from claude_remote_control.state import Session, StateManager


class TestSetDNDMode:
    """Tests for set_dnd_mode MCP tool."""

    def setup_method(self):
        """Create a temporary directory for state."""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.state_manager = StateManager(self.temp_dir)

    def teardown_method(self):
        """Clean up temporary directory."""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)

    @patch('claude_remote_control.assets.mcps.presence_system.mcp.StateManager')
    @patch('claude_remote_control.assets.mcps.presence_system.mcp.TmuxController')
    @patch('claude_remote_control.assets.mcps.presence_system.mcp._get_current_session_id')
    def test_set_dnd_mode_off(self, mock_get_session_id, mock_tmux, mock_sm):
        """Test setting DND mode to 'off'."""
        # Setup mocks
        mock_get_session_id.return_value = "session_test"
        mock_state_manager = Mock()
        mock_state_manager.load_session.return_value = Session(
            id="session_test",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            tmux_session_id="0",
            started_at=datetime.now(timezone.utc),
            dnd_mode="on"
        )
        mock_sm.return_value = mock_state_manager

        from claude_remote_control.assets.mcps.presence_system.mcp import set_dnd_mode
        wrapped_func = set_dnd_mode.fn
        result = wrapped_func(mode="off", _init_skill_invoked=True)

        # Verify
        assert "off" in result.lower()
        saved_session = mock_state_manager.save_session.call_args[0][0]
        assert saved_session.dnd_mode == "off"
        assert saved_session.dnd_until is None

    @patch('claude_remote_control.assets.mcps.presence_system.mcp.StateManager')
    @patch('claude_remote_control.assets.mcps.presence_system.mcp.TmuxController')
    @patch('claude_remote_control.assets.mcps.presence_system.mcp._get_current_session_id')
    def test_set_dnd_mode_on(self, mock_get_session_id, mock_tmux, mock_sm):
        """Test setting DND mode to 'on'."""
        mock_get_session_id.return_value = "session_test"
        mock_state_manager = Mock()
        mock_state_manager.load_session.return_value = Session(
            id="session_test",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            tmux_session_id="0",
            started_at=datetime.now(timezone.utc),
            dnd_mode="off"
        )
        mock_sm.return_value = mock_state_manager

        from claude_remote_control.assets.mcps.presence_system.mcp import set_dnd_mode
        wrapped_func = set_dnd_mode.fn
        result = wrapped_func(mode="on", _init_skill_invoked=True)

        assert "on" in result.lower()
        saved_session = mock_state_manager.save_session.call_args[0][0]
        assert saved_session.dnd_mode == "on"
        assert saved_session.dnd_until is None

    @patch('claude_remote_control.assets.mcps.presence_system.mcp.StateManager')
    @patch('claude_remote_control.assets.mcps.presence_system.mcp.TmuxController')
    @patch('claude_remote_control.assets.mcps.presence_system.mcp._get_current_session_id')
    def test_set_dnd_mode_fixed(self, mock_get_session_id, mock_tmux, mock_sm):
        """Test setting DND mode to 'fixed' with duration."""
        mock_get_session_id.return_value = "session_test"
        mock_state_manager = Mock()
        mock_state_manager.load_session.return_value = Session(
            id="session_test",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            tmux_session_id="0",
            started_at=datetime.now(timezone.utc),
            dnd_mode="off"
        )
        mock_sm.return_value = mock_state_manager

        from claude_remote_control.assets.mcps.presence_system.mcp import set_dnd_mode
        wrapped_func = set_dnd_mode.fn
        result = wrapped_func(mode="fixed", duration_minutes=60, _init_skill_invoked=True)

        assert "fixed" in result.lower()
        saved_session = mock_state_manager.save_session.call_args[0][0]
        assert saved_session.dnd_mode == "fixed"
        assert saved_session.dnd_until is not None

    @patch('claude_remote_control.assets.mcps.presence_system.mcp.StateManager')
    @patch('claude_remote_control.assets.mcps.presence_system.mcp.TmuxController')
    @patch('claude_remote_control.assets.mcps.presence_system.mcp._get_current_session_id')
    def test_set_dnd_mode_auto(self, mock_get_session_id, mock_tmux, mock_sm):
        """Test setting DND mode to 'auto'."""
        mock_get_session_id.return_value = "session_test"
        mock_state_manager = Mock()
        mock_state_manager.load_session.return_value = Session(
            id="session_test",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            tmux_session_id="0",
            started_at=datetime.now(timezone.utc),
            dnd_mode="off"
        )
        mock_sm.return_value = mock_state_manager

        from claude_remote_control.assets.mcps.presence_system.mcp import set_dnd_mode
        wrapped_func = set_dnd_mode.fn
        result = wrapped_func(mode="auto", _init_skill_invoked=True)

        assert "auto" in result.lower()
        saved_session = mock_state_manager.save_session.call_args[0][0]
        assert saved_session.dnd_mode == "auto"
        assert saved_session.dnd_until is None

    def test_set_dnd_mode_invalid_mode(self):
        """Test that invalid mode raises ValueError."""
        from claude_remote_control.assets.mcps.presence_system.mcp import set_dnd_mode
        wrapped_func = set_dnd_mode.fn
        with pytest.raises(ValueError, match="Invalid mode"):
            wrapped_func(mode="invalid", _init_skill_invoked=True)

    def test_set_dnd_mode_fixed_without_duration(self):
        """Test that 'fixed' mode without duration raises ValueError."""
        from claude_remote_control.assets.mcps.presence_system.mcp import set_dnd_mode
        wrapped_func = set_dnd_mode.fn
        with pytest.raises(ValueError, match="duration_minutes"):
            wrapped_func(mode="fixed", _init_skill_invoked=True)

    def test_set_dnd_mode_no_init_skill(self):
        """Test that missing _init_skill_invoked raises RuntimeError."""
        from claude_remote_control.assets.mcps.presence_system.mcp import set_dnd_mode
        wrapped_func = set_dnd_mode.fn
        with pytest.raises(RuntimeError, match="REQUIRES"):
            wrapped_func(mode="off")
