# tests/test_presence.py
"""Tests for presence state management."""
import json
import pytest
from pathlib import Path
from datetime import datetime

from claude_remote_control.presence import PresenceManager, PresenceState


class TestPresenceState:
    def test_presence_state_defaults_to_online(self, tmp_path):
        """When no state file exists, presence should default to online."""
        manager = PresenceManager(tmp_path)
        assert manager.get_mode() == "online"

    def test_set_presence_to_away(self, tmp_path):
        """Setting presence to away should persist and be retrievable."""
        manager = PresenceManager(tmp_path)
        manager.set_mode("away")
        assert manager.get_mode() == "away"

    def test_set_presence_to_online(self, tmp_path):
        """Setting presence to online should persist and be retrievable."""
        manager = PresenceManager(tmp_path)
        manager.set_mode("away")
        manager.set_mode("online")
        assert manager.get_mode() == "online"

    def test_persistence_across_instances(self, tmp_path):
        """State should persist across different manager instances."""
        manager1 = PresenceManager(tmp_path)
        manager1.set_mode("away")

        manager2 = PresenceManager(tmp_path)
        assert manager2.get_mode() == "away"

    def test_state_file_format(self, tmp_path):
        """State file should be valid JSON with expected structure."""
        manager = PresenceManager(tmp_path)
        manager.set_mode("away")

        state_file = tmp_path / "presence.json"
        with open(state_file) as f:
            data = json.load(f)

        assert data["mode"] == "away"
        assert "updated_at" in data

    def test_get_state_returns_full_state(self, tmp_path):
        """get_state should return the full state object."""
        manager = PresenceManager(tmp_path)
        manager.set_mode("away")

        state = manager.get_state()
        assert state.mode == "away"
        assert state.updated_at is not None

    def test_invalid_mode_raises_error(self, tmp_path):
        """Setting an invalid mode should raise ValueError."""
        manager = PresenceManager(tmp_path)
        with pytest.raises(ValueError, match="Invalid presence mode"):
            manager.set_mode("invalid")

    def test_custom_state_dir_from_env(self, tmp_path, monkeypatch):
        """State directory should be customizable via environment variable."""
        custom_dir = tmp_path / "custom"
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(custom_dir))

        manager = PresenceManager()
        manager.set_mode("away")

        assert (custom_dir / "presence.json").exists()
