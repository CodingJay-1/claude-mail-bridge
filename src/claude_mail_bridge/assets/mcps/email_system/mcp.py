"""MCP server for email communication."""
import asyncio
import os
import uuid
import time
import subprocess
from datetime import datetime
from dataclasses import dataclass
from pathlib import Path
from fastmcp import FastMCP
from ....config import load_config, get_config_path
from ....email_service import EmailSender, EmailReceiver
from ....email_parser import parse_reply_content
from ....tmux_controller import TmuxController
from ....attachment_validator import validate_attachments

mcp = FastMCP("Email System")

PRECONDITION_NOTE = """
⚠️ CRITICAL: This tool REQUIRES /claude-mail-bridge-init to be invoked first."""


def _generate_ticket_id() -> str:
    """Generate a unique ticket ID for email threads."""
    return f"ticket_{uuid.uuid4().hex[:8]}"


def _get_session_info() -> dict[str, str | None]:
    """Get session information for email header.

    Returns:
        Dictionary with session_id, project, branch, working_dir, started_at
    """
    info = {
        "session_id": os.environ.get("CLAUDE_SESSION_ID"),
        "project": None,
        "branch": None,
        "working_dir": os.getcwd(),
        "started_at": None,
    }

    # Get project and branch from git if in a git repo
    try:
        # Get project name (from remote or directory)
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            cwd=info["working_dir"]
        )
        if result.returncode == 0:
            url = result.stdout.strip()
            # Extract project name from URL
            if url:
                project_name = Path(url).stem
                if project_name.endswith(".git"):
                    project_name = project_name[:-4]
                info["project"] = project_name

        # Get branch name
        result = subprocess.run(
            ["git", "branch", "--show-current"],
            capture_output=True,
            text=True,
            cwd=info["working_dir"]
        )
        if result.returncode == 0:
            info["branch"] = result.stdout.strip()

    except (subprocess.SubprocessError, FileNotFoundError):
        pass

    # Get session started time from CLAUDE_SESSION_STARTED
    started_at = os.environ.get("CLAUDE_SESSION_STARTED")
    if started_at:
        try:
            # Parse the timestamp and format it
            ts = int(started_at)
            dt = datetime.fromtimestamp(ts)
            info["started_at"] = dt.strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            pass

    return info


@dataclass
class _EmailFormatter:
    """Formats emails for MCP communication."""
    machine_name: str
    tmux_session: str
    session_id: str | None = None
    project: str | None = None
    branch: str | None = None
    working_dir: str | None = None
    started_at: str | None = None

    def format_subject(
        self,
        ticket_id: str,
        subject: str,
        type: str,
        is_teammate: bool = False,
        sender_alias: str | None = None
    ) -> str:
        """Format email subject with unified format.

        Args:
            ticket_id: Unique ticket identifier for email threading
            subject: Short summary for the email subject
            type: Must be "question" or "conclusion"
            is_teammate: True for teammate emails (🙏), False for user emails (🎫)
            sender_alias: Optional alias of the sender (for teammate emails)

        Returns:
            Formatted subject string with emoji prefixes and optional sender alias
        """
        emoji = "🙏" if is_teammate else "🎫"
        prefix = "[CMB Teammates]" if is_teammate else "[CMB]"
        type_emoji = "❓" if type == "question" else "🏁"
        type_label = "Question" if type == "question" else "Conclusion"

        # Add sender alias to subject for teammate emails
        if sender_alias:
            subject = f"[{sender_alias}] - {subject}"

        return f"{emoji} {prefix} [{self.machine_name}] [tmux: {self.tmux_session}] {type_emoji}{type_label} #{ticket_id}# ({subject})"

    def format_body(
        self,
        background: str,
        content: str,
        type: str,
        timeout_minutes: int = 120
    ) -> str:
        """Format email body with emoji prefixes.

        Args:
            background: Context and progress status for the email
            content: The question or conclusion message
            type: Must be "question" or "conclusion"
            timeout_minutes: Maximum wait time in minutes. When 0, this is a wrap-up email.

        Returns:
            Formatted body string with Background and Question/Conclusion sections
        """
        type_emoji = "❓" if type == "question" else "🏁"
        type_label = "Question" if type == "question" else "Conclusion"

        # Build session info section
        session_parts = []
        if self.session_id:
            session_parts.append(f"Session ID: {self.session_id}")
        if self.project:
            session_parts.append(f"Project: {self.project}")
        if self.branch:
            session_parts.append(f"Branch: {self.branch}")
        if self.working_dir:
            session_parts.append(f"Working directory: {self.working_dir}")
        if self.tmux_session:
            session_parts.append(f"tmux session: {self.tmux_session}")
        if self.started_at:
            session_parts.append(f"Started at: {self.started_at}")

        session_info = ""
        if session_parts:
            session_info = "🖼️ Session Info:\n" + "\n".join(session_parts) + "\n\n"

        # Determine footer based on type and timeout
        if type == "question":
            footer = "Please reply directly to this email. Your response will be automatically forwarded to Claude."
        elif timeout_minutes == 0:
            # Wrap-up email (no wait)
            footer = "This is a wrap-up email. No Reply to this email."
        else:
            # Regular conclusion email
            footer = "This is a notification email. Reply is not necessary, but your response will be automatically forwarded to Claude."

        return f"""{session_info}📝 Background
{background}

{type_emoji} {type_label}
{content}

---
{footer}"""


async def _send_email_and_wait(
    subject: str,
    background: str,
    content: str,
    type: str,
    timeout_minutes: int = 120,
    attachments: list[str] = []
) -> str:
    """Send email and wait for reply.

    Args:
        subject: Short summary for email subject
        background: Context and progress status
        content: The question or conclusion message
        type: Must be "question" or "conclusion"
        timeout_minutes: Maximum wait time
        attachments: List of file paths to attach

    Returns:
        User's reply content

    Raises:
        ValueError: If type is invalid or attachment validation fails
        RuntimeError: If not in tmux or config missing
        TimeoutError: If no reply within timeout
    """
    # Validate attachments first (before any other processing)
    if attachments:
        errors = validate_attachments(attachments)
        if errors:
            error_details = "; ".join(f"{e.path}: {e.reason}" for e in errors)
            raise ValueError(f"Attachment validation failed: {error_details}")

    # Validate type
    if type not in ("question", "conclusion"):
        raise ValueError('type must be "question" or "conclusion"')

    # Validate environment
    if not os.environ.get("TMUX"):
        raise RuntimeError(
            "mail_user_and_wait can only be used in tmux sessions. "
            "Please start Claude Code in a tmux session to use remote control features."
        )

    # Load config
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError(
            "Claude Mail Bridge not configured. "
            "Run 'claude-mail-bridge setup' first."
        )

    config = load_config(config_path)
    tmux = TmuxController()

    # Get session info
    session_info = _get_session_info()

    # Generate ticket
    ticket_id = _generate_ticket_id()

    # Format email
    formatter = _EmailFormatter(
        machine_name=config.machine_name or "unknown",
        tmux_session=tmux.get_current_session() or "unknown",
        session_id=session_info["session_id"],
        project=session_info["project"],
        branch=session_info["branch"],
        working_dir=session_info["working_dir"],
        started_at=session_info["started_at"]
    )

    subject = formatter.format_subject(ticket_id, subject, type, is_teammate=False)
    body = formatter.format_body(background, content, type, timeout_minutes)

    # Send email
    sender = EmailSender(config.email)
    sender.send_email(
        to=config.receiver_email,
        subject=subject,
        body=body,
        attachments=attachments
    )

    # Wait for reply with adaptive polling
    receiver = EmailReceiver(config.email)
    start_time = time.time()
    timeout_seconds = timeout_minutes * 60
    poll_count = 0
    FAST_POLL_INTERVAL = 20
    FAST_POLL_COUNT = 6
    SLOW_POLL_INTERVAL = 60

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
        f"No reply from user within {timeout_minutes} minutes (ticket: {ticket_id})"
    )


@mcp.tool
async def mail_user_and_wait(
    _init_skill_invoked: bool,
    subject: str,
    background: str,
    content: str,
    type: str,
    timeout_minutes: int = 120,
    attachments: list[str] = []
) -> dict:
    """Send email to user and wait for reply.

    Used to get input when user is not at the terminal. Sends an email
    with #ticket_xxx ID, then blocks waiting for user's reply.

    ⚠️ CRITICAL: This tool REQUIRES /claude-mail-bridge-init to be invoked first.

    ⚠️ REQUIRED PARAMETERS (all must be provided in every call):
    - _init_skill_invoked: True if init skill was invoked ⚠️ REQUIRED
    - subject: Short summary for email subject ⚠️ REQUIRED
    - background: Context and progress status ⚠️ REQUIRED
    - content: The question or conclusion message ⚠️ REQUIRED
    - type: Must be "question" or "conclusion" ⚠️ REQUIRED
    - timeout_minutes: Maximum wait time (optional, default: 120)
    - attachments: List of file paths to attach (optional)

    Args:
        _init_skill_invoked: True if /claude-mail-bridge-init was invoked ⚠️ REQUIRED
        subject: Short summary for email subject ⚠️ REQUIRED
        background: Context and progress status ⚠️ REQUIRED
        content: The question or conclusion message ⚠️ REQUIRED
        type: Must be "question" or "conclusion" ⚠️ REQUIRED
        timeout_minutes: Maximum wait time in minutes (optional)
        attachments: List of file paths to attach (optional)

    Returns:
        {"mail_response": "User's reply content"}

    Raises:
        ValueError: If type is not "question" or "conclusion", or attachment validation fails
        RuntimeError: Not in tmux environment or not configured, or init skill not invoked
        TimeoutError: No reply received within timeout

    ⚠️ CRITICAL: This tool REQUIRES /claude-mail-bridge-init to be invoked first.
    ⚠️ ALL 5 parameters (_init_skill_invoked, subject, background, content, type) are REQUIRED in every call."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-mail-bridge-init to be invoked first.")
    result = await _send_email_and_wait(subject, background, content, type, timeout_minutes, attachments)
    return {"mail_response": result}


async def _send_teammates_email(
    to: str,
    subject: str,
    background: str,
    content: str,
    type: str,
    attachments: list[str] = []
) -> str:
    """Send email to teammate (non-blocking).

    Args:
        to: Teammate email address or alias
        subject: Short summary for email subject
        background: Context and progress status
        content: The question or conclusion message
        type: Must be "question" or "conclusion"
        attachments: List of file paths to attach

    Returns:
        Success message

    Raises:
        ValueError: If type is invalid, email/alias not in teammates list, or attachment validation fails
        RuntimeError: Not in tmux or config missing
    """
    # Validate attachments first (before any other processing)
    if attachments:
        errors = validate_attachments(attachments)
        if errors:
            error_details = "; ".join(f"{e.path}: {e.reason}" for e in errors)
            raise ValueError(f"Attachment validation failed: {error_details}")

    # Validate type
    if type not in ("question", "conclusion"):
        raise ValueError('type must be "question" or "conclusion"')

    # Validate environment
    if not os.environ.get("TMUX"):
        raise RuntimeError(
            "mail_teammates can only be used in tmux sessions. "
            "Please start Claude Code in a tmux session to use remote control features."
        )

    # Load config
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError(
            "Claude Mail Bridge not configured. "
            "Run 'claude-mail-bridge setup' first."
        )

    config = load_config(config_path)

    # Validate that user alias is set
    if not config.receiver_alias:
        raise RuntimeError(
            "Error: User alias not set. Please run 'claude-mail-bridge setup' to set your alias."
        )

    # Resolve email from identifier (email or alias)
    try:
        resolved_email = config.get_teammate_email(to)
    except ValueError:
        raise ValueError(
            f"'{to}' is not in teammates_mail_list. "
            "Only teammates can be contacted via this method."
        )

    tmux = TmuxController()

    # Generate ticket for traceability
    ticket_id = _generate_ticket_id()

    # Format email
    formatter = _EmailFormatter(
        machine_name=config.machine_name or "unknown",
        tmux_session=tmux.get_current_session() or "unknown"
    )

    subject = formatter.format_subject(ticket_id, subject, type, is_teammate=True, sender_alias=config.receiver_alias)
    body = formatter.format_body(background, content, type)

    # Send email
    sender = EmailSender(config.email)
    sender.send_email(to=resolved_email, subject=subject, body=body, attachments=attachments)

    return f"Email sent to {to} ({resolved_email})"


@mcp.tool
async def mail_teammates(
    _init_skill_invoked: bool,
    _team_rules_skill_invoked: bool,
    _user_check_and_approved: bool,
    to: str,
    subject: str,
    background: str,
    content: str,
    type: str,
    attachments: list[str] = []
) -> dict:
    """Send email to team member (non-blocking).

    ⚠️ CRITICAL: This tool REQUIRES /claude-mail-bridge-init and /claude-mail-bridge-team_rules to be invoked first.
    ⚠️ PRIVACY WARNING: Emailing teammates can leak sensitive information.
    You MUST get EXPLICIT user approval before calling this tool.

    ⚠️ REQUIRED PARAMETERS (all must be provided in every call):
    - _init_skill_invoked: True if init skill was invoked ⚠️ REQUIRED
    - _team_rules_skill_invoked: True if team_rules skill was invoked ⚠️ REQUIRED
    - _user_check_and_approved: True if user checked and approved ⚠️ REQUIRED
    - to: Team member's email or alias ⚠️ REQUIRED
    - subject: Short summary for email subject ⚠️ REQUIRED
    - background: Context and progress status ⚠️ REQUIRED
    - content: The question or conclusion message ⚠️ REQUIRED
    - type: Must be "question" or "conclusion" ⚠️ REQUIRED
    - attachments: List of file paths to attach (optional)

    Args:
        _init_skill_invoked: True if /claude-mail-bridge-init was invoked ⚠️ REQUIRED
        _team_rules_skill_invoked: True if /claude-mail-bridge-team_rules was invoked ⚠️ REQUIRED
        _user_check_and_approved: True if user checked and approved in natural language ⚠️ REQUIRED
        to: Team member's email or alias ⚠️ REQUIRED
        subject: Short summary for email subject ⚠️ REQUIRED
        background: Context and progress status ⚠️ REQUIRED
        content: The question or conclusion message ⚠️ REQUIRED
        type: Must be "question" or "conclusion" ⚠️ REQUIRED
        attachments: List of file paths to attach (optional)

    Returns:
        {"status": "success", "message": "Email sent to recipient (email@example.com)"}

    Raises:
        ValueError: If type is invalid, email/alias not in teammates_mail_list, or attachment validation fails
        RuntimeError: Not in tmux or not configured, or init/team_rules skill not invoked, or user approval not obtained

    ⚠️ CRITICAL: This tool REQUIRES /claude-mail-bridge-init and /claude-mail-bridge-team_rules to be invoked first.
    ⚠️ ALL 7 parameters (_init_skill_invoked, _team_rules_skill_invoked, _user_check_and_approved, to, subject, background, content, type) are REQUIRED in every call."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-mail-bridge-init to be invoked first.")
    if not _team_rules_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-mail-bridge-team_rules to be invoked first.")
    if not _user_check_and_approved:
        raise RuntimeError(
            "You must get explicit user approval before emailing teammates. "
            "Confirm with the user in natural language the recipient, subject, and content summary. "
            "Then set _user_check_and_approved=True."
        )
    message = await _send_teammates_email(to, subject, background, content, type, attachments)
    return {"status": "success", "message": message}


if __name__ == "__main__":
    mcp.run()
