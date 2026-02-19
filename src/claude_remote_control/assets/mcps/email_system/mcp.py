"""MCP server for email communication."""
import asyncio
import os
import uuid
import time
import json
from dataclasses import dataclass
from typing import Optional
from pathlib import Path
from datetime import datetime, timezone
from fastmcp import FastMCP
from ....config import load_config, get_config_path
from ....email_service import EmailSender, EmailReceiver
from ....email_parser import parse_reply_content
from ....tmux_controller import TmuxController

mcp = FastMCP("Email System")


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
    timeout_minutes: int = 120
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
            reply_subject = reply.get("subject", "")
            message_num = reply.get("message_num")
            if f"#{ticket_id}" in reply_subject or ticket_id in reply_subject:
                raw_body = reply.get("body", "")
                result = parse_reply_content(raw_body)

                if message_num:
                    await asyncio.to_thread(receiver.mark_as_seen, message_num)

                return result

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
    timeout_minutes: int = 120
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


async def _send_teammates_email_and_wait(
    to: str,
    question: str,
    context: Optional[str] = None,
    timeout_minutes: int = 120
) -> str:
    """Send email to teammate and wait for reply.

    Args:
        to: Teammate email address
        question: The question to ask
        context: Background context
        timeout_minutes: Maximum wait time

    Returns:
        Teammate's reply content

    Raises:
        RuntimeError: Not in tmux or config missing
        TimeoutError: No reply within timeout
        ValueError: Email not in teammates_mail_list
    """
    # Validate environment
    if not os.environ.get("TMUX"):
        raise RuntimeError(
            "ask_teammates_and_wait can only be used in tmux sessions. "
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

    # Validate recipient is in teammates_mail_list
    if to not in config.teammates_mail_list:
        raise ValueError(
            f"Email {to} is not in teammates_mail_list. "
            "Only teammates can be contacted via this method."
        )

    tmux = TmuxController()

    # Generate ticket
    ticket_id = _generate_ticket_id()
    session_id = tmux.get_current_session() or "unknown"

    # Format email
    machine_name = config.machine_name or "unknown"
    subject = f"🙏 [External CRC] [{machine_name}] [tmux: {session_id}] Question#{ticket_id}"

    # Format body
    parts = []
    if context:
        parts.append("## 背景")
        parts.append(context)
        parts.append("")

    parts.append("## 问题")
    parts.append(question)
    parts.append("")
    parts.append("---")
    parts.append("请直接回复此邮件。")

    body = "\n".join(parts)

    # Send email
    sender = EmailSender(config.email)
    msg_id = sender.send_email(to=to, subject=subject, body=body)

    # Wait for reply
    receiver = EmailReceiver(config.email)
    start_time = time.time()
    timeout_seconds = timeout_minutes * 60

    while time.time() - start_time < timeout_seconds:
        replies = await asyncio.to_thread(receiver.fetch_unread_replies)

        for reply in replies:
            reply_subject = reply.get("subject", "")
            from_addr = reply.get("from", "")
            in_reply_to = reply.get("in_reply_to", "")
            message_num = reply.get("message_num")

            # Check if reply is from teammate and matches our email
            if from_addr in config.teammates_mail_list and in_reply_to == msg_id:
                # Clean and return content
                raw_body = reply.get("body", "")
                content = parse_reply_content(raw_body)
                if message_num:
                    await asyncio.to_thread(receiver.mark_as_seen, message_num)
                return content

        await asyncio.sleep(30)  # Poll every 30 seconds

    raise TimeoutError(
        f"Teammate did not reply within {timeout_minutes} minutes (ticket: {ticket_id})"
    )


@mcp.tool
async def ask_teammates_and_wait(
    to: str,
    question: str,
    context: Optional[str] = None,
    timeout_minutes: int = 120
) -> str:
    """发送邮件给团队成员并等待回复。

    Args:
        to: 团队成员邮箱
        question: 要问的问题
        context: 背景信息
        timeout_minutes: 超时时间（分钟）

    Returns:
        团队成员的回复内容

    Raises:
        RuntimeError: 不在 tmux 中或未配置
        TimeoutError: 超时未收到回复
        ValueError: 邮箱不在 teammates_mail_list 中
    """
    return await _send_teammates_email_and_wait(to, question, context, timeout_minutes)


async def _send_teammates_email(
    to: str,
    question: str,
    context: Optional[str] = None
) -> str:
    """Send email to teammate (non-blocking).

    Args:
        to: Teammate email address
        question: The question to ask
        context: Background context

    Returns:
        ticket_id of the sent email

    Raises:
        RuntimeError: Not in tmux or config missing
        ValueError: Email not in teammates_mail_list
    """
    # Validate environment
    if not os.environ.get("TMUX"):
        raise RuntimeError(
            "ask_teammates can only be used in tmux sessions. "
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

    # Validate recipient is in teammates_mail_list
    if to not in config.teammates_mail_list:
        raise ValueError(
            f"Email {to} is not in teammates_mail_list. "
            "Only teammates can be contacted via this method."
        )

    tmux = TmuxController()

    # Generate ticket
    ticket_id = _generate_ticket_id()
    session_id = tmux.get_current_session() or "unknown"

    # Format email
    machine_name = config.machine_name or "unknown"
    subject = f"🙏 [External CRC] [{machine_name}] [tmux: {session_id}] Question#{ticket_id}"

    # Format body
    parts = []
    if context:
        parts.append("## 背景")
        parts.append(context)
        parts.append("")

    parts.append("## 问题")
    parts.append(question)
    parts.append("")
    parts.append("---")
    parts.append("请直接回复此邮件。")

    body = "\n".join(parts)

    # Send email
    sender = EmailSender(config.email)
    msg_id = sender.send_email(to=to, subject=subject, body=body)

    # Save conversation
    from ....teammates_conversation import TeammatesConversation
    from ....state import StateManager
    state_manager = StateManager(Path.home() / ".claude-remote-control")
    conv = TeammatesConversation(
        ticket_id=ticket_id,
        session_id=session_id,
        email_thread_id=msg_id,
        sender=to,
        created_at=datetime.now(timezone.utc),
        status="pending"
    )
    state_manager.save_teammates_conversation(conv)

    return ticket_id


@mcp.tool
async def ask_teammates(
    to: str,
    question: str,
    context: Optional[str] = None
) -> str:
    """发送邮件给团队成员（非阻塞）。

    Args:
        to: 团队成员邮箱
        question: 要问的问题
        context: 背景信息

    Returns:
        ticket_id

    Raises:
        RuntimeError: 不在 tmux 中或未配置
        ValueError: 邮箱不在 teammates_mail_list 中
    """
    return await _send_teammates_email(to, question, context)


async def _check_teammates_mail(
    machine_id: Optional[str] = None,
    session_id: Optional[str] = None
) -> dict:
    """读取当前 session 的所有团队成员回复。

    Args:
        machine_id: 可选，默认使用当前 machine
        session_id: 可选，默认使用当前 session

    Returns:
        dict with keys:
            replies: list of reply dicts with ticket_id, sender, content, reply_time
            count: number of replies
    """
    # Validate environment
    if not os.environ.get("TMUX"):
        raise RuntimeError(
            "check_teammates_mail can only be used in tmux sessions. "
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

    # Get machine_id and session_id
    actual_machine_id = machine_id or config.machine_name
    actual_session_id = session_id or tmux.get_current_session()

    # Load all teammates conversations
    from ....state import StateManager
    state_manager = StateManager(Path.home() / ".claude-remote-control")

    replies = []

    for path in state_manager.teammates_conversations_path.glob("*.json"):
        try:
            with open(path) as f:
                data = json.load(f)

            # Filter by session_id (if provided)
            conv_sender = data.get("sender", "")
            conv_session_id = data.get("session_id", "")

            # Skip if not matching session
            if actual_session_id and actual_session_id != conv_session_id:
                continue

            # Check if sender is in teammates_mail_list
            if conv_sender not in config.teammates_mail_list:
                continue

            # Skip if not replied
            replied_at = data.get("replied_at")
            if not replied_at:
                continue

            # Skip if already read
            read_at = data.get("read_at")
            if read_at:
                continue

            # Add to replies
            replies.append({
                "ticket_id": data["ticket_id"],
                "sender": conv_sender,
                "content": "Reply content (would fetch from email)",
                "reply_time": replied_at
            })
        except Exception as e:
            # logger.warning(f"Failed to process {path}: {e}")
            continue

    # TODO: Need to fetch actual reply content from emails
    # For now, return the ticket IDs and sender info

    return {
        "replies": replies,
        "count": len(replies)
    }


@mcp.tool
async def check_teammates_mail(
    machine_id: Optional[str] = None,
    session_id: Optional[str] = None
) -> dict:
    """读取当前 session 的所有团队成员回复。

    Args:
        machine_id: 可选，默认使用当前 machine
        session_id: 可选，默认使用当前 session

    Returns:
        dict with keys:
            replies: list of reply dicts with ticket_id, sender, content, reply_time
            count: number of replies
    """
    return await _check_teammates_mail(machine_id, session_id)


if __name__ == "__main__":
    mcp.run()
