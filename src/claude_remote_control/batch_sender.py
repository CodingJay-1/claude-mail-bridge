#!/usr/bin/env python3
"""Batch sender for aggregating multiple permission requests into one email.

This script is spawned by permission_request.py when multiple pending requests
are detected. It waits for all requests to be written, then sends a single
combined email.

Usage:
    python batch_sender.py <session_id>
"""
import sys
import time
import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from claude_remote_control.config import load_config, get_config_path
from claude_remote_control.state import PermissionRequest, StateManager
from claude_remote_control.email_service import EmailSender
from claude_remote_control.tmux_controller import TmuxController
from claude_remote_control.constants import BATCH_TIME_WINDOW_SECONDS, BATCH_SENDER_WAIT_SECONDS
from claude_remote_control.paths import BATCH_SENDER_LOG, ensure_dirs

# Ensure directories exist
ensure_dirs()

# 设置日志
log_file = BATCH_SENDER_LOG
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, mode='a'),
        logging.StreamHandler(sys.stderr)
    ]
)
logger = logging.getLogger(__name__)


def get_pending_requests(pending_dir: Path, session_id: str) -> list[dict]:
    """Collect pending requests for a session that are within the time window.

    Also cleans up old requests that are outside the time window.
    """
    session_pending_dir = pending_dir / session_id
    if not session_pending_dir.exists():
        return []

    current_time = datetime.now(timezone.utc)
    cutoff_time = current_time - timedelta(seconds=BATCH_TIME_WINDOW_SECONDS)

    requests = []
    for path in session_pending_dir.glob("*.json"):
        if path.name == ".sending":
            continue
        try:
            with open(path) as f:
                data = json.load(f)

            # Parse created_at and check if within time window
            created_at_str = data.get("created_at", "")
            if created_at_str:
                try:
                    # Handle both with and without timezone
                    if created_at_str.endswith('Z'):
                        created_at_str = created_at_str[:-1] + '+00:00'
                    created_at = datetime.fromisoformat(created_at_str.replace('Z', '+00:00'))

                    # Clean up old requests
                    if created_at < cutoff_time:
                        logger.warning(f"Removing old pending request: {path.name} (created: {created_at})")
                        path.unlink()
                        continue

                except ValueError as e:
                    logger.warning(f"Failed to parse created_at for {path}: {e}")

            requests.append(data)
        except Exception as e:
            logger.error(f"Failed to read {path}: {e}")

    return requests


def build_request_details(req: dict) -> str:
    """Build human-readable details for a request."""
    request_data = req.get("request", {})
    tool = request_data.get("tool", "Unknown")

    if tool == "Bash":
        command = request_data.get("command", "")
        description = request_data.get("description", "")
        details = f"命令: {command}" if command else ""
        if description:
            details += f"\n说明: {description}" if details else f"说明: {description}"
        return details.strip()
    elif tool in ("Write", "Edit", "Read"):
        file_path = request_data.get("file_path", "")
        return f"文件: {file_path}" if file_path else ""
    else:
        return ""


def send_single_email(
    request: dict,
    config,
    tmux_session: str,
    screen_content: str
) -> tuple[str, str]:
    """Send a single permission request email."""
    sender = EmailSender(config.email)

    request_data = request.get("request", {})
    tool = request_data.get("tool", "Unknown")
    command = request_data.get("command", "")
    description = request_data.get("description", "")
    request_id = request.get("id", "unknown")

    # Build tool-specific details
    tool_details = ""
    if tool == "Bash":
        if command:
            tool_details += f"命令: {command}\n"
        if description:
            tool_details += f"说明: {description}"
    elif tool in ("Write", "Edit"):
        file_path = request_data.get("file_path", "")
        if file_path:
            tool_details = f"文件: {file_path}"
    elif tool == "Read":
        file_path = request_data.get("file_path", "")
        if file_path:
            tool_details = f"文件: {file_path}"

    tool_details = tool_details.strip() if tool_details else ""

    # Calculate expiry time
    expires_at_str = request.get("expires_at", "")
    expiry_time = ""
    if expires_at_str:
        try:
            if expires_at_str.endswith('Z'):
                expires_at_str = expires_at_str[:-1] + '+00:00'
            expires_at = datetime.fromisoformat(expires_at_str)
            expiry_time = expires_at.astimezone().strftime('%Y-%m-%d %H:%M:%S')
        except ValueError:
            expiry_time = expires_at_str

    body = f"""[CRC] 权限请求 #{request_id}

时间: {request.get("created_at", "")}
工具: {tool}{chr(10) + tool_details if tool_details else ''}
过期时间: {expiry_time}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
当前终端内容（最后 100 行）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{screen_content}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

回复 yes 批准
回复 always 批准并记住选择
回复 no 拒绝
回复 mail me 拒绝并通过邮件与 Claude 沟通
"""

    machine_name = config.machine_name or "unknown"
    subject = f"🔒 [CRC] [{machine_name}] [tmux: {tmux_session}]权限请求#{request_id}"

    logger.info(f"Sending single email with subject: {subject}")
    msg_id = sender.send_email(
        to=config.receiver_email,
        subject=subject,
        body=body
    )

    return msg_id, ""  # No batch_id for single request


def send_batch_email(
    requests: list[dict],
    config,
    tmux_session: str,
    screen_content: str
) -> str:
    """Send a combined email for all requests."""
    sender = EmailSender(config.email)

    # Calculate expiry time (use the latest expires_at from all requests)
    latest_expiry = None
    for req in requests:
        expires_at_str = req.get("expires_at", "")
        if expires_at_str:
            try:
                if expires_at_str.endswith('Z'):
                    expires_at_str = expires_at_str[:-1] + '+00:00'
                expires_at = datetime.fromisoformat(expires_at_str)
                if latest_expiry is None or expires_at > latest_expiry:
                    latest_expiry = expires_at
            except ValueError:
                pass

    expiry_time = latest_expiry.astimezone().strftime('%Y-%m-%d %H:%M:%S') if latest_expiry else ""

    # Build request list
    request_lines = []
    for i, req in enumerate(requests, 1):
        request_data = req.get("request", {})
        tool = request_data.get("tool", "Unknown")
        details = build_request_details(req)
        request_id = req.get("id", "unknown")

        line = f"{i}. {tool}"
        if details:
            line += f"\n   {details.replace(chr(10), chr(10) + '   ')}"
        request_lines.append(line)

    request_list = "\n\n".join(request_lines)
    count = len(requests)
    request_ids = [r.get("id", "") for r in requests]
    batch_id = f"batch_perm_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

    body = f"""[CRC] 批量权限请求 ({count} 项)

请求ID: {batch_id}
包含: {', '.join(request_ids)}
过期时间: {expiry_time}

以下操作等待您的批准：

{request_list}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
当前终端内容（最后 100 行）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{screen_content}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

回复 yes → 批准所有
回复 always → 批准所有并记住选择
回复 no → 拒绝所有
"""

    machine_name = config.machine_name or "unknown"
    subject = f"🔒 [CRC] [{machine_name}] [tmux: {tmux_session}] 批量权限请求#{batch_id} ({count}项)"

    logger.info(f"Sending batch email with subject: {subject}")
    msg_id = sender.send_email(
        to=config.receiver_email,
        subject=subject,
        body=body
    )

    return msg_id, batch_id


def move_to_requests_queue(pending_dir: Path, requests_dir: Path, session_id: str, batch_id: str, email_thread_id: str):
    """Move pending requests to the formal requests queue with batch info."""
    session_pending_dir = pending_dir / session_id
    if not session_pending_dir.exists():
        return

    for path in session_pending_dir.glob("*.json"):
        if path.name == ".sending":
            continue
        try:
            with open(path) as f:
                data = json.load(f)

            # Add batch info
            data["batch_id"] = batch_id
            data["email_thread_id"] = email_thread_id
            data["status"] = "pending"

            # Save to requests queue
            request_id = data.get("id", path.stem)
            dest_path = requests_dir / f"{request_id}.json"
            with open(dest_path, 'w') as f:
                json.dump(data, f, indent=2)

            logger.info(f"Moved request {request_id} to requests queue")

        except Exception as e:
            logger.error(f"Failed to move {path}: {e}")


def cleanup_pending(pending_dir: Path, session_id: str):
    """Clean up pending directory after processing."""
    session_pending_dir = pending_dir / session_id
    if not session_pending_dir.exists():
        return

    # Remove all files
    for path in session_pending_dir.glob("*"):
        try:
            path.unlink()
        except Exception as e:
            logger.error(f"Failed to remove {path}: {e}")

    # Remove directory
    try:
        session_pending_dir.rmdir()
        logger.info(f"Cleaned up pending directory for session {session_id}")
    except Exception as e:
        logger.error(f"Failed to remove directory: {e}")


def main():
    if len(sys.argv) < 2:
        logger.error("Usage: batch_sender.py <session_id>")
        sys.exit(1)

    session_id = sys.argv[1]
    logger.info(f"Batch sender started for session: {session_id}")

    base_path = Path.home() / ".claude-remote-control"
    pending_dir = base_path / "pending"
    requests_dir = base_path / "requests"
    sending_flag = pending_dir / session_id / ".sending"

    try:
        # Wait for all requests to be written
        logger.info(f"Waiting {BATCH_SENDER_WAIT_SECONDS} seconds for all requests to be written...")
        time.sleep(BATCH_SENDER_WAIT_SECONDS)

        # Collect pending requests
        requests = get_pending_requests(pending_dir, session_id)
        logger.info(f"Found {len(requests)} pending requests")

        if not requests:
            logger.warning("No pending requests found, exiting")
            cleanup_pending(pending_dir, session_id)
            sys.exit(0)

        # Load configuration
        config_path = get_config_path()
        if not config_path.exists():
            logger.error("Config file not found")
            cleanup_pending(pending_dir, session_id)
            sys.exit(1)

        config = load_config(config_path)

        # Get tmux info and screen content
        tmux = TmuxController()
        tmux_session = requests[0].get("tmux_session", "unknown") if requests else "unknown"

        screen_content = ""
        if tmux_session:
            try:
                screen_content = tmux.capture_pane(tmux_session, lines=150)
                screen_lines = screen_content.strip().split('\n')[-100:]
                screen_content = '\n'.join(screen_lines)
            except Exception as e:
                logger.error(f"Failed to capture screen: {e}")
                screen_content = "(无法捕获屏幕内容)"

        # Send email - use single format for 1 request, batch for multiple
        try:
            if len(requests) == 1:
                # Single request - use single email format
                msg_id, batch_id = send_single_email(requests[0], config, tmux_session, screen_content)
                logger.info(f"Single email sent! Message ID: {msg_id}")
            else:
                # Multiple requests - use batch email format
                msg_id, batch_id = send_batch_email(requests, config, tmux_session, screen_content)
                logger.info(f"Batch email sent! Message ID: {msg_id}, Batch ID: {batch_id}")

            if not msg_id:
                raise RuntimeError("Email send returned no message ID")
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            # Clean up .sending flag but leave pending requests for retry
            sending_flag = pending_dir / session_id / ".sending"
            if sending_flag.exists():
                sending_flag.unlink()
                logger.info("Cleaned up .sending flag after email failure")
            sys.exit(1)

        # Move to requests queue
        move_to_requests_queue(pending_dir, requests_dir, session_id, batch_id, msg_id)

        # Cleanup pending
        cleanup_pending(pending_dir, session_id)

        logger.info("Batch sender completed successfully")

    except Exception as e:
        logger.error(f"Failed to send batch email: {e}", exc_info=True)
        # Clean up .sending flag to unblock future processing
        if sending_flag.exists():
            sending_flag.unlink()
            logger.info("Cleaned up .sending flag after error")
        sys.exit(1)


if __name__ == "__main__":
    main()
