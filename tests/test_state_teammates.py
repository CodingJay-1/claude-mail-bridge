"""Test StateManager teammates conversations functionality."""
from datetime import datetime, timezone
import tempfile
from pathlib import Path


def test_state_manager_save_teammates_conversation():
    from claude_remote_control.state import StateManager
    from claude_remote_control.teammates_conversation import TeammatesConversation

    with tempfile.TemporaryDirectory() as tmpdir:
        tmppath = Path(tmpdir)
        sm = StateManager(tmppath)
        conv = TeammatesConversation(
            ticket_id="test_123",
            session_id="session_abc",
            email_thread_id="<test@example.com>",
            sender="test@example.com",
            created_at=datetime.now(timezone.utc)
        )
        path = sm.save_teammates_conversation(conv)
        assert path.exists()


def test_state_manager_load_teammates_conversation():
    from claude_remote_control.state import StateManager
    from claude_remote_control.teammates_conversation import TeammatesConversation

    with tempfile.TemporaryDirectory() as tmpdir:
        tmppath = Path(tmpdir)
        sm = StateManager(tmppath)

        # Save a conversation
        conv = TeammatesConversation(
            ticket_id="test_456",
            session_id="session_xyz",
            email_thread_id="<test@example.com>",
            sender="test@example.com",
            created_at=datetime.now(timezone.utc),
            status="replied"
        )
        sm.save_teammates_conversation(conv)

        # Load it back
        loaded = sm.load_teammates_conversation("test_456")
        assert loaded is not None
        assert loaded.ticket_id == "test_456"
        assert loaded.session_id == "session_xyz"
        assert loaded.status == "replied"

        # Load non-existent conversation
        not_found = sm.load_teammates_conversation("does_not_exist")
        assert not_found is None
