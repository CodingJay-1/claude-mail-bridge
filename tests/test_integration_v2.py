# tests/test_integration_v2.py
"""Integration tests for V2 tiered collaboration."""
import json
from pathlib import Path
from datetime import datetime, timezone

from claude_remote_control.presence import PresenceManager
from claude_remote_control.mcp_server import AskUserAndWaitTool


class TestV2Integration:
    """End-to-end tests for V2 features."""

    def test_mcp_tool_respects_tmux_check(self, monkeypatch):
        """MCP tool should only work in tmux."""
        tool = AskUserAndWaitTool()

        # Without tmux
        monkeypatch.delenv("TMUX", raising=False)
        assert tool.validate_environment() is False

        # With tmux
        monkeypatch.setenv("TMUX", "/tmp/tmux-1000/default,12345,0")
        assert tool.validate_environment() is True

    def test_presence_persistence(self, tmp_path, monkeypatch):
        """Test presence state persistence."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        manager = PresenceManager()

        # Default should be online
        assert manager.get_mode() == "online"

        # Set to away
        manager.set_mode("away")
        state = manager.get_state()
        assert state.mode == "away"
        assert state.updated_at is not None

        # Verify file exists and has correct content
        state_file = tmp_path / "presence.json"
        assert state_file.exists()
        with open(state_file) as f:
            data = json.load(f)
        assert data["mode"] == "away"

        # Set back to online
        manager.set_mode("online")
        assert manager.get_mode() == "online"
