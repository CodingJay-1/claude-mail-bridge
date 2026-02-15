# tests/test_integration_v2.py
"""Integration tests for V2 tiered collaboration."""
import pytest
import json
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

from claude_remote_control.presence import PresenceManager
from claude_remote_control.templates import render_behavior_guidelines
from claude_remote_control.mcp_server import AskUserAndWaitTool


class TestV2Integration:
    """End-to-end tests for V2 features."""

    def test_presence_to_guidelines_flow(self, tmp_path, monkeypatch):
        """Presence change should reflect in rendered guidelines."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        manager = PresenceManager(tmp_path)

        # Set to away
        manager.set_mode("away")
        guidelines = render_behavior_guidelines(manager.get_mode())
        assert "离线行为准则" in guidelines
        assert "ask_user_and_wait" in guidelines

        # Set to online
        manager.set_mode("online")
        guidelines = render_behavior_guidelines(manager.get_mode())
        assert "在线行为准则" in guidelines

    def test_mcp_tool_respects_tmux_check(self, monkeypatch):
        """MCP tool should only work in tmux."""
        tool = AskUserAndWaitTool()

        # Without tmux
        monkeypatch.delenv("TMUX", raising=False)
        assert tool.validate_environment() is False

        # With tmux
        monkeypatch.setenv("TMUX", "/tmp/tmux-1000/default,12345,0")
        assert tool.validate_environment() is True

    def test_full_presence_workflow(self, tmp_path, monkeypatch):
        """Test complete presence management workflow."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        manager = PresenceManager()

        # Default should be online
        assert manager.get_mode() == "online"

        # User goes away
        manager.set_mode("away")
        state = manager.get_state()
        assert state.mode == "away"
        assert state.updated_at is not None

        # Guidelines should reflect away mode
        guidelines = render_behavior_guidelines("away")
        assert "必须" in guidelines  # Strong language for requirements

        # User comes back
        manager.set_mode("online")
        assert manager.get_mode() == "online"
