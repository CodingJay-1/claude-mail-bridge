# tests/test_hooks.py
"""Tests for Claude Code hooks."""
import pytest
from unittest.mock import patch, MagicMock

from claude_remote_control.hooks.session_start import main


class TestSessionStartHook:
    def test_outputs_behavior_guidelines(self, capsys):
        """Hook should output behavior guidelines to stdout."""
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
        assert "行为准则" in captured.out
        assert "online" in captured.out
        assert "away" in captured.out
        assert "ask_user_and_wait" in captured.out
