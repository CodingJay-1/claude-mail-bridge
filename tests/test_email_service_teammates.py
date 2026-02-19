"""Tests for EmailSender teammates functionality."""
from unittest.mock import Mock, patch
import pytest

from claude_remote_control.email_service import EmailSender, EmailConfig


def test_email_sender_send_teammates_email():
    config = EmailConfig(
        smtp_host="smtp.example.com",
        smtp_port=587,
        imap_host="imap.example.com",
        imap_port=993,
        user="sender@example.com",
        password="password"
    )
    sender = EmailSender(config)
    # Mock send_email
    with patch.object(sender, 'send_email', return_value="<test@example.com>") as mock:
        msg_id = sender.send_teammates_email(
            to="test@example.com",
            question="Test question",
            context="Test context",
            machine_id="my-machine",
            tmux_session="session_123",
            ticket_id="ticket_abc123"
        )
        assert mock.called
        # Check subject format
        call_args = mock.call_args
        subject = call_args.kwargs.get('subject', '')
        assert "[External CRC]" in subject
        assert "ticket_abc123" in subject
        assert "my-machine" in subject
        assert "session_123" in subject
        # Check body
        body = call_args.kwargs.get('body', '')
        assert "Test context" in body
        assert "Test question" in body
