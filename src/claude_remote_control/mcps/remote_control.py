# src/claude_remote_control/mcps/remote_control.py
"""FastMCP server for Claude Remote Control."""
import asyncio
import os
import uuid
import time
from dataclasses import dataclass
from typing import Optional

from fastmcp import FastMCP

from ..config import load_config, get_config_path
from ..email_service import EmailSender, EmailReceiver
from ..email_parser import parse_reply_content
from ..tmux_controller import TmuxController

mcp = FastMCP("Claude Remote Control")


def _generate_ticket_id() -> str:
    """Generate a unique ticket ID for email threads."""
    return f"ticket_{uuid.uuid4().hex[:8]}"


@dataclass
class _EmailFormatter:
    """Formats emails for MCP communication."""
    machine_name: str
    tmux_session: str

    def format_subject(self, ticket_id: str, title: str = "Question") -> str:
        """Format email subject with machine name, tmux session, and ticket ID."""
        return f"🎫 [CRC] [{self.machine_name}] [tmux: {self.tmux_session}] {title} #{ticket_id}"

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


async def _send_email_and_wait(
    question: str,
    context: Optional[str] = None,
    timeout_minutes: int = 60
) -> str:
    """Send email and wait for reply.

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
    if not os.environ.get("TMUX"):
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
    ticket_id = _generate_ticket_id()

    # Format email
    formatter = _EmailFormatter(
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
        replies = await asyncio.to_thread(receiver.fetch_unread_replies)

        for reply in replies:
            # Check if this is a reply to our ticket
            reply_subject = reply.get("subject", "")
            message_num = reply.get("message_num")
            if f"#{ticket_id}" in reply_subject or ticket_id in reply_subject:
                # Use email_parser to clean the reply content
                raw_body = reply.get("body", "")
                result = parse_reply_content(raw_body)

                # Mark as seen after successful processing
                if message_num:
                    await asyncio.to_thread(receiver.mark_as_seen, message_num)

                return result

        # Adaptive polling interval
        poll_count += 1
        if poll_count <= FAST_POLL_COUNT:
            await asyncio.sleep(FAST_POLL_INTERVAL)
        else:
            await asyncio.sleep(SLOW_POLL_INTERVAL)

    raise TimeoutError(
        f"用户在 {timeout_minutes} 分钟内未回复 (ticket: {ticket_id})"
    )


@mcp.tool
async def ask_user_and_wait(
    question: str,
    context: Optional[str] = None,
    timeout_minutes: int = 60
) -> str:
    """发送邮件询问用户并等待回复。

    用于用户不在终端时获取输入。发送带 #ticket_xxx ID 的邮件，
    然后阻塞等待用户回复。

    Args:
        question: 要问用户的问题
        context: 背景信息，解释为什么问这个问题
        timeout_minutes: 最长等待时间（分钟）

    Returns:
        用户的回复内容

    Raises:
        RuntimeError: 不在 tmux 环境中或未配置
        TimeoutError: 超时未收到回复
    """
    return await _send_email_and_wait(question, context, timeout_minutes)


@mcp.tool
def get_presence() -> str:
    """获取用户当前在线状态。

    Returns:
        "online" 或 "away"
    """
    from ..presence import PresenceManager

    return PresenceManager().get_mode()


@mcp.tool
def set_presence(mode: str) -> str:
    """设置用户的在线状态。仅当明确知道用户是否在线时使用。

    Args:
        mode: "online" 或 "away"

    Returns:
        确认信息
    """
    from ..presence import PresenceManager

    PresenceManager().set_mode(mode)
    return f"presence set to {mode}"


# TODO： 自动查看邮箱，最好能推送给claude code说邮件来了
if __name__ == "__main__":
    mcp.run()
