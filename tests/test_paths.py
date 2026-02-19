"""Test centralized path management."""

from claude_remote_control import paths


def test_paths_teammates_conversations():
    from claude_remote_control.paths import TEAMMATES_CONVERSATIONS_DIR
    assert hasattr(paths, 'TEAMMATES_CONVERSATIONS_DIR')
    assert "teammates_conversations" in str(TEAMMATES_CONVERSATIONS_DIR)
