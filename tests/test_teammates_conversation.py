"""Tests for TeammatesConversation dataclass."""
import pytest
from datetime import datetime, timezone


def test_teammates_conversation_creation():
    from claude_remote_control.teammates_conversation import TeammatesConversation
    created_at = datetime(2026, 2, 19, 12, 0, 0, tzinfo=timezone.utc)
    conv = TeammatesConversation(
        ticket_id="test_ticket",
        session_id="session_123",
        email_thread_id="<test@example.com>",
        sender="test@example.com",
        created_at=created_at
    )
    assert conv.ticket_id == "test_ticket"
    assert conv.status == "pending"


def test_teammates_conversation_to_dict():
    from claude_remote_control.teammates_conversation import TeammatesConversation
    created_at = datetime(2026, 2, 19, 12, 0, 0, tzinfo=timezone.utc)
    replied_at = datetime(2026, 2, 19, 13, 0, 0, tzinfo=timezone.utc)
    read_at = datetime(2026, 2, 19, 13, 30, 0, tzinfo=timezone.utc)

    conv = TeammatesConversation(
        ticket_id="test_ticket",
        session_id="session_123",
        email_thread_id="<test@example.com>",
        sender="test@example.com",
        created_at=created_at,
        replied_at=replied_at,
        status="replied",
        read_at=read_at
    )

    data = conv.to_dict()
    assert data["ticket_id"] == "test_ticket"
    assert data["session_id"] == "session_123"
    assert data["email_thread_id"] == "<test@example.com>"
    assert data["sender"] == "test@example.com"
    assert data["created_at"] == "2026-02-19T12:00:00+00:00"
    assert data["replied_at"] == "2026-02-19T13:00:00+00:00"
    assert data["status"] == "replied"
    assert data["read_at"] == "2026-02-19T13:30:00+00:00"


def test_teammates_conversation_from_dict():
    from claude_remote_control.teammates_conversation import TeammatesConversation

    data = {
        "ticket_id": "test_ticket",
        "session_id": "session_123",
        "email_thread_id": "<test@example.com>",
        "sender": "test@example.com",
        "created_at": "2026-02-19T12:00:00+00:00",
        "replied_at": "2026-02-19T13:00:00+00:00",
        "status": "replied",
        "read_at": "2026-02-19T13:30:00+00:00"
    }

    conv = TeammatesConversation.from_dict(data)
    assert conv.ticket_id == "test_ticket"
    assert conv.session_id == "session_123"
    assert conv.email_thread_id == "<test@example.com>"
    assert conv.sender == "test@example.com"
    assert conv.created_at == datetime(2026, 2, 19, 12, 0, 0, tzinfo=timezone.utc)
    assert conv.replied_at == datetime(2026, 2, 19, 13, 0, 0, tzinfo=timezone.utc)
    assert conv.status == "replied"
    assert conv.read_at == datetime(2026, 2, 19, 13, 30, 0, tzinfo=timezone.utc)


def test_teammates_conversation_from_dict_defaults():
    from claude_remote_control.teammates_conversation import TeammatesConversation

    data = {
        "ticket_id": "test_ticket",
        "session_id": "session_123",
        "email_thread_id": "<test@example.com>",
        "sender": "test@example.com",
        "created_at": "2026-02-19T12:00:00+00:00"
    }

    conv = TeammatesConversation.from_dict(data)
    assert conv.ticket_id == "test_ticket"
    assert conv.status == "pending"  # default status
    assert conv.replied_at is None
    assert conv.read_at is None


def test_teammates_conversation_is_replied():
    from claude_remote_control.teammates_conversation import TeammatesConversation
    created_at = datetime(2026, 2, 19, 12, 0, 0, tzinfo=timezone.utc)

    # Not replied
    conv1 = TeammatesConversation(
        ticket_id="test_ticket",
        session_id="session_123",
        email_thread_id="<test@example.com>",
        sender="test@example.com",
        created_at=created_at
    )
    assert not conv1.is_replied()

    # Replied
    conv2 = TeammatesConversation(
        ticket_id="test_ticket",
        session_id="session_123",
        email_thread_id="<test@example.com>",
        sender="test@example.com",
        created_at=created_at,
        replied_at=datetime(2026, 2, 19, 13, 0, 0, tzinfo=timezone.utc)
    )
    assert conv2.is_replied()


def test_teammates_conversation_is_read():
    from claude_remote_control.teammates_conversation import TeammatesConversation
    created_at = datetime(2026, 2, 19, 12, 0, 0, tzinfo=timezone.utc)

    # Not read
    conv1 = TeammatesConversation(
        ticket_id="test_ticket",
        session_id="session_123",
        email_thread_id="<test@example.com>",
        sender="test@example.com",
        created_at=created_at
    )
    assert not conv1.is_read()

    # Read
    conv2 = TeammatesConversation(
        ticket_id="test_ticket",
        session_id="session_123",
        email_thread_id="<test@example.com>",
        sender="test@example.com",
        created_at=created_at,
        read_at=datetime(2026, 2, 19, 13, 0, 0, tzinfo=timezone.utc)
    )
    assert conv2.is_read()
