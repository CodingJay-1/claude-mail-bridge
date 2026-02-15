# tests/test_mcp_server.py
"""Tests for MCP Server tools."""
import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock

from claude_remote_control.mcp_server import (
    AskUserAndWaitTool,
    TicketGenerator,
    EmailFormatter
)


class TestTicketGenerator:
    def test_generates_unique_ticket_ids(self):
        """Ticket IDs should be unique."""
        gen = TicketGenerator()
        id1 = gen.generate()
        id2 = gen.generate()
        assert id1 != id2
        assert id1.startswith("ticket_")

    def test_ticket_format(self):
        """Ticket ID should have correct format."""
        gen = TicketGenerator()
        ticket_id = gen.generate()
        assert ticket_id.startswith("ticket_")
        # Should have 8 character hex suffix
        parts = ticket_id.split("_")
        assert len(parts) == 2
        assert len(parts[1]) == 8


class TestEmailFormatter:
    def test_format_subject_includes_ticket(self):
        """Email subject should include ticket ID."""
        formatter = EmailFormatter(
            machine_name="test-machine",
            tmux_session="test-session"
        )
        subject = formatter.format_subject("ticket_abc123", "Question")
        assert "[Claude Remote Control]" in subject
        assert "[test-machine]" in subject
        assert "[tmux: test-session]" in subject
        assert "#ticket_abc123" in subject

    def test_format_body_includes_context(self):
        """Email body should include context and question."""
        formatter = EmailFormatter(
            machine_name="test-machine",
            tmux_session="test-session"
        )
        body = formatter.format_body(
            question="Should I proceed?",
            context="I'm about to delete a file"
        )
        assert "背景" in body or "Context" in body
        assert "I'm about to delete a file" in body
        assert "Should I proceed?" in body


class TestAskUserAndWaitTool:
    def test_tool_definition(self):
        """Tool should have correct MCP definition."""
        tool = AskUserAndWaitTool()
        definition = tool.get_definition()

        assert definition["name"] == "ask_user_and_wait"
        assert "question" in definition["inputSchema"]["properties"]
        assert "context" in definition["inputSchema"]["properties"]
        assert "timeout_minutes" in definition["inputSchema"]["properties"]

    def test_requires_tmux_environment(self, monkeypatch):
        """Tool should fail if not running in tmux."""
        monkeypatch.delenv("TMUX", raising=False)

        tool = AskUserAndWaitTool()
        result = tool.validate_environment()

        assert result is False or "tmux" in str(result).lower()

    def test_runs_in_tmux_environment(self, monkeypatch):
        """Tool should succeed if running in tmux."""
        monkeypatch.setenv("TMUX", "/tmp/tmux-1000/default,12345,0")

        tool = AskUserAndWaitTool()
        result = tool.validate_environment()

        assert result is True
