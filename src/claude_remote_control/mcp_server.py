# src/claude_remote_control/mcp_server.py
"""MCP Server tools for Claude Remote Control V2."""
import os
import uuid
import time
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional
from pathlib import Path

from .config import load_config, get_config_path
from .email_service import EmailSender, EmailReceiver
from .email_parser import parse_reply_content
from .tmux_controller import TmuxController


class TicketGenerator:
    """Generates unique ticket IDs for email threads."""

    def generate(self) -> str:
        """Generate a new ticket ID."""
        return f"ticket_{uuid.uuid4().hex[:8]}"


@dataclass
class EmailFormatter:
    """Formats emails for MCP communication."""
    machine_name: str
    tmux_session: str

    def format_subject(self, ticket_id: str, title: str = "Question") -> str:
        """Format email subject with machine name, tmux session, and ticket ID."""
        return f"[Claude Remote Control] [{self.machine_name}] [tmux: {self.tmux_session}] {title} #{ticket_id}"

    def format_body(self, question: str, context: Optional[str] = None) -> str:
        """Format email body with context and question."""
        parts = []

        if context:
            parts.append("## 背景")
            parts.append(context)
            parts.append("")

        parts.append("## 问题")
        parts.append(question)
        parts.append("")
        parts.append("---")
        parts.append("请直接回复此邮件，系统会自动将您的回复传递给 Claude。")

        return "\n".join(parts)


class AskUserAndWaitTool:
    """MCP tool for asking user questions via email and waiting for reply."""

    def __init__(self):
        self.ticket_generator = TicketGenerator()

    def get_definition(self) -> dict:
        """Return MCP tool definition."""
        return {
            "name": "ask_user_and_wait",
            "description": "Send an email to the user with a question and wait for their reply. Use this when you need user input and they are not available at the terminal.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "The question to ask the user"
                    },
                    "context": {
                        "type": "string",
                        "description": "Background context explaining why you're asking"
                    },
                    "timeout_minutes": {
                        "type": "integer",
                        "description": "Maximum time to wait for reply (default: 60)",
                        "default": 60
                    }
                },
                "required": ["question"]
            }
        }

    def validate_environment(self) -> bool:
        """Check if running in a tmux session."""
        return bool(os.environ.get("TMUX"))

    def execute(
        self,
        question: str,
        context: Optional[str] = None,
        timeout_minutes: int = 60
    ) -> str:
        """Execute the tool: send email and wait for reply.

        Args:
            question: The question to ask
            context: Background context
            timeout_minutes: Maximum wait time

        Returns:
            User's reply content

        Raises:
            RuntimeError: If not in tmux or config missing
            TimeoutError: If no reply within timeout
        """
        # Validate environment
        if not self.validate_environment():
            raise RuntimeError(
                "ask_user_and_wait can only be used in tmux sessions. "
                "Please start Claude Code in a tmux session to use remote control features."
            )

        # Load config
        config_path = get_config_path()
        if not config_path.exists():
            raise RuntimeError(
                "Claude Remote Control not configured. "
                "Run 'claude-remote-control setup' first."
            )

        config = load_config(config_path)
        tmux = TmuxController()

        # Generate ticket
        ticket_id = self.ticket_generator.generate()

        # Format email
        formatter = EmailFormatter(
            machine_name=config.machine_name or "unknown",
            tmux_session=tmux.get_current_session() or "unknown"
        )

        subject = formatter.format_subject(ticket_id)
        body = formatter.format_body(question, context)

        # Send email
        sender = EmailSender(config.email)
        sender.send_email(
            to=config.receiver_email,
            subject=subject,
            body=body
        )

        # Wait for reply with adaptive polling
        # First 6 polls: every 20 seconds (2 minutes total)
        # After that: every 60 seconds
        receiver = EmailReceiver(config.email)
        start_time = time.time()
        timeout_seconds = timeout_minutes * 60
        poll_count = 0
        FAST_POLL_INTERVAL = 20  # seconds
        FAST_POLL_COUNT = 6  # 6 * 20s = 2 minutes
        SLOW_POLL_INTERVAL = 60  # seconds

        while time.time() - start_time < timeout_seconds:
            replies = receiver.fetch_unread_replies()

            for reply in replies:
                # Check if this is a reply to our ticket
                subject = reply.get("subject", "")
                if f"#{ticket_id}" in subject or ticket_id in subject:
                    # Use email_parser to clean the reply content
                    raw_body = reply.get("body", "")
                    return parse_reply_content(raw_body)

            # Adaptive polling interval
            poll_count += 1
            if poll_count <= FAST_POLL_COUNT:
                time.sleep(FAST_POLL_INTERVAL)
            else:
                time.sleep(SLOW_POLL_INTERVAL)

        raise TimeoutError(
            f"用户在 {timeout_minutes} 分钟内未回复 (ticket: {ticket_id})"
        )


# MCP Server entry point (for Claude Code MCP config)
def create_server():
    """Create MCP server with all tools."""
    # This would be called by Claude Code's MCP integration
    # For now, we expose the tool class directly
    return [AskUserAndWaitTool()]
