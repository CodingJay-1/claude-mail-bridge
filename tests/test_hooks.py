# Add to tests/test_hooks.py (new file)
"""Tests for Claude Code hooks."""
import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from claude_remote_control.hooks.session_start import main


class TestSessionStartHook:
    def test_outputs_behavior_guidelines_when_away(self, tmp_path, monkeypatch, capsys):
        """When presence is away, hook should output behavior guidelines."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        # Create presence state file
        import json
        from datetime import datetime, timezone
        presence_file = tmp_path / "presence.json"
        with open(presence_file, 'w') as f:
            json.dump({
                "mode": "away",
                "updated_at": datetime.now(timezone.utc).isoformat()
            }, f)

        # Mock stdin with valid hook input
        hook_input = {
            "session_id": "test-session",
            "transcript_path": "/tmp/test.json"
        }

        with patch('sys.stdin', new=MagicMock()):
            with patch('json.load', return_value=hook_input):
                with patch('sys.exit'):
                    main()

        captured = capsys.readouterr()
        # Should include behavior guidelines
        assert "行为准则" in captured.out or "behavior" in captured.out.lower()

    def test_outputs_behavior_guidelines_when_online(self, tmp_path, monkeypatch, capsys):
        """When presence is online, hook should output behavior guidelines."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        # Create presence state file
        import json
        from datetime import datetime, timezone
        presence_file = tmp_path / "presence.json"
        with open(presence_file, 'w') as f:
            json.dump({
                "mode": "online",
                "updated_at": datetime.now(timezone.utc).isoformat()
            }, f)

        hook_input = {
            "session_id": "test-session",
            "transcript_path": "/tmp/test.json"
        }

        with patch('sys.stdin', new=MagicMock()):
            with patch('json.load', return_value=hook_input):
                with patch('sys.exit'):
                    main()

        captured = capsys.readouterr()
        assert "行为准则" in captured.out or "behavior" in captured.out.lower()
