#!/usr/bin/env python3
"""Claude Code PermissionRequest hook.

This hook handles permission requests from Claude Code. When multiple
requests are triggered simultaneously, they are batched together and
sent as a single email to avoid user confusion.

Batch mechanism:
1. Write request to pending/{session_id}/{request_id}.json
2. Sleep 1 second to wait for other hooks
3. Check if there are multiple pending requests:
   - Only 1: Send email directly
   - Multiple + no .sending flag: Create flag, spawn batch_sender.py
   - Multiple + .sending flag exists: Exit (let batch_sender handle it)
"""
import os
import sys
import json
import time
import subprocess
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from claude_remote_control.config import load_config, get_config_path
from claude_remote_control.state import PermissionRequest, StateManager
from claude_remote_control.danger import is_dangerous_command
from claude_remote_control.email_service import EmailSender
from claude_remote_control.tmux_controller import TmuxController
from claude_remote_control.constants import (
    DEBOUNCE_WAIT_SECONDS,
    STALE_FLAG_TIMEOUT_SECONDS,
    BATCH_TIME_WINDOW_SECONDS,
    PERMISSION_EXPIRY_HOURS
)
from claude_remote_control.paths import HOOK_LOG, DEBUG_HOOK_INPUT, ensure_dirs

# Ensure directories exist
ensure_dirs()

# Setup verbose logging
log_file = HOOK_LOG
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, mode='a'),
        logging.StreamHandler(sys.stderr)
    ]
)
logger = logging.getLogger(__name__)


def cleanup_stale_pending_requests(pending_dir: Path) -> int:
    """Clean up pending requests that are older than the time window.

    Returns:
        Number of valid pending requests after cleanup.
    """
    from datetime import timedelta

    current_time = datetime.now(timezone.utc)
    cutoff_time = current_time - timedelta(seconds=BATCH_TIME_WINDOW_SECONDS)

    valid_count = 0
    for path in pending_dir.glob("*.json"):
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
                    created_at = datetime.fromisoformat(created_at_str)

                    # Clean up old requests
                    if created_at < cutoff_time:
                        logger.warning(f"Cleaning up stale pending request: {path.name} (created: {created_at})")
                        path.unlink()
                        continue
                except ValueError as e:
                    logger.warning(f"Failed to parse created_at for {path}: {e}")

            valid_count += 1
        except Exception as e:
            logger.error(f"Failed to process {path}: {e}")

    return valid_count


def main():
    logger.info("=" * 60)
    logger.info("PermissionRequest hook triggered")
    logger.info("=" * 60)

    # Read hook input
    try:
        input_data = json.load(sys.stdin)
        logger.info(f"Received input data: {json.dumps(input_data, indent=2)}")
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse input JSON: {e}")
        sys.exit(0)

    # Debug: Log received input data to file (non-critical, don't crash on failure)
    try:
        debug_file = DEBUG_HOOK_INPUT
        with open(debug_file, 'w') as f:
            json.dump({
                "hook_type": "PermissionRequest",
                "input_data": input_data,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }, f, indent=2)
        logger.info(f"Debug data saved to {debug_file}")
    except Exception as e:
        logger.warning(f"Failed to write debug file: {e}")
        # Continue - debug file is not critical

    tool = input_data.get('tool', '')
    args = input_data.get('args', {})
    session_id = input_data.get('session_id', 'unknown')

    # Try other possible field names
    if not tool:
        tool = input_data.get('toolName', '')
    if not tool:
        tool = input_data.get('tool_name', '')
    if not args:
        args = input_data.get('toolInput', {})
    if not args:
        args = input_data.get('tool_input', {})
    if not args:
        args = input_data.get('input', {})

    logger.info(f"Parsed tool: {tool}")
    logger.info(f"Parsed args: {json.dumps(args, indent=2)}")
    logger.info(f"Session ID: {session_id}")

    # ==================== Handle AskUserQuestion ====================
    if tool == "AskUserQuestion":
        logger.info("AskUserQuestion tool detected, checking user presence...")

        # Read presence status
        presence_file = Path.home() / ".claude-remote-control" / "presence.json"
        presence = "online"  # default

        if presence_file.exists():
            try:
                with open(presence_file) as f:
                    data = json.load(f)
                    presence = data.get("mode", "online")
            except Exception as e:
                logger.warning(f"Failed to read presence file: {e}")

        logger.info(f"User presence: {presence}")

        if presence == "away":
            # Block the tool and return error message
            logger.info("User is away, blocking AskUserQuestion")

            # Write message to stderr (file descriptor 2) directly
            os.write(2, b"[Remote System : Warning] User is away. Do NOT use AskUserQuestion tool. Use mcp__email_system__mail_user_and_wait instead.\n")

            # Return deny decision with message
            decision = {
                "hookSpecificOutput": {
                    "hookEventName": "PermissionRequest",
                    "decision": {
                        "behavior": "deny",
                        "message": "User is away. Use mcp__email_system__mail_user_and_wait instead."
                    }
                }
            }
            output = (json.dumps(decision) + "\n").encode('utf-8')
            os.write(1, output)
            sys.exit(2)
        else:
            # User is online, allow AskUserQuestion without email
            logger.info("User is online, allowing AskUserQuestion")
            print("User is online. AskUserQuestion will proceed.", file=sys.stderr)

            # Return allow decision (exit code 0 = allow)
            decision = {
                "hookSpecificOutput": {
                    "hookEventName": "PermissionRequest",
                    "decision": {
                        "behavior": "allow"
                    }
                }
            }
            output = (json.dumps(decision) + "\n").encode('utf-8')
            os.write(1, output)
            sys.exit(0)
    # ================================================================

    # Check if configured
    logger.info("Checking configuration...")
    config_path = get_config_path()
    if not config_path.exists():
        logger.warning(f"Config file not found at {config_path}")
        # Not configured, let terminal handle it
        sys.exit(0)
    else:
        logger.info(f"Config file found at {config_path}")

    try:
        logger.info("Loading configuration...")
        config = load_config(config_path)
        logger.info(f"Configuration loaded: email={config.email.user}, poll_interval={config.poll_interval}")

        logger.info("Initializing state manager...")
        state_manager = StateManager(Path.home() / ".claude-remote-control")

        # Check if this is a dangerous command
        is_dangerous = False
        if tool == "Bash":
            command = args.get("command", "")
            is_dangerous = is_dangerous_command(command)
            logger.info(f"Command dangerous check: {is_dangerous}")

        logger.info("Initializing tmux controller...")
        tmux = TmuxController()

        # Generate request ID
        import uuid
        request_id = f"perm_{uuid.uuid4().hex[:8]}"
        logger.info(f"Generated request ID: {request_id}")

        # Get screen hash for validation
        logger.info("Getting screen hash...")
        tmux_session = tmux.get_current_session()
        tmux_session_id = tmux.get_current_session_id()
        logger.info(f"Current tmux session: {tmux_session} (id: {tmux_session_id})")
        screen_hash = tmux.get_screen_hash(tmux_session) if tmux_session else ""
        logger.info(f"Screen hash: {screen_hash[:20]}...")

        # Capture tmux screen content
        logger.info("Capturing tmux screen content...")
        screen_content = ""
        if tmux_session:
            try:
                # Capture last 150 lines, keep 100 lines
                screen_content = tmux.capture_pane(tmux_session, lines=150)
                # Keep only last 100 lines
                screen_lines = screen_content.strip().split('\n')[-100:]
                screen_content = '\n'.join(screen_lines)
                logger.info(f"Captured {len(screen_lines)} lines of screen content")
            except Exception as e:
                logger.error(f"Failed to capture screen: {e}")
                screen_content = "(Failed to capture screen content)"
        else:
            logger.warning("No tmux session, screen content will be empty")

        # Create request
        request = PermissionRequest(
            id=request_id,
            type="permission",
            status="pending",
            session_id=session_id,
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=PERMISSION_EXPIRY_HOURS),
            screen_hash=screen_hash,
            request={
                "tool": tool,
                "command": args.get("command", ""),
                "description": args.get("description", ""),
                "cwd": os.getcwd()
            },
            tmux_session=tmux_session,  # session name for debug
            tmux_session_id=tmux_session_id  # session id for internal use
        )

        # === DND Mode Check ===
        # Check DND mode before proceeding with email notification
        logger.info("Checking DND mode...")
        session = state_manager.load_session(session_id)

        # Determine if DND is active
        dnd_active = False

        if session:
            if session.dnd_mode == "on":
                dnd_active = True
                logger.info("DND mode 'on' active, blocking email")
            elif session.dnd_mode == "fixed":
                if session.dnd_until and datetime.now(timezone.utc) < session.dnd_until:
                    dnd_active = True
                    logger.info(f"DND mode 'fixed' active until {session.dnd_until}")
                else:
                    # Fixed mode expired, auto-switch to "off"
                    if session.dnd_until and datetime.now(timezone.utc) >= session.dnd_until:
                        logger.info(f"Fixed DND mode expired, switching to 'off'")
                        session.dnd_mode = "off"
                        session.dnd_until = None
                        state_manager.save_session(session)
            elif session.dnd_mode == "auto":
                # Read presence
                presence_file = Path.home() / ".claude-remote-control" / "presence.json"
                presence = "online"  # default
                if presence_file.exists():
                    try:
                        with open(presence_file) as f:
                            data = json.load(f)
                            presence = data.get("mode", "online")
                    except Exception as e:
                        logger.warning(f"Failed to read presence file: {e}")
                dnd_active = (presence == "online")
                logger.info(f"DND mode 'auto': presence={presence}, dnd_active={dnd_active}")
        else:
            logger.warning(f"Session {session_id} not found, assuming DND off")

        if dnd_active:
            logger.info("DND mode active, not sending email")
            print("Do-not-disturb mode active, not sending email notification", file=sys.stderr)
            # Save request but exit without sending email
            state_manager.save_request(request)
            # Exit without approve/deny, let terminal handle
            sys.exit(0)
        else:
            logger.info("DND mode not active, proceeding with email notification")

        # === Batch mechanism ===
        # Save request to pending directory first
        pending_dir = Path.home() / ".claude-remote-control" / "pending" / session_id
        pending_dir.mkdir(parents=True, exist_ok=True)
        pending_file = pending_dir / f"{request_id}.json"

        with open(pending_file, 'w') as f:
            json.dump({
                **request.to_dict(),
                "tmux_session": tmux_session,
                "tmux_session_id": tmux_session_id
            }, f, indent=2)
        logger.info(f"Request saved to pending: {pending_file}")

        # Wait for other hooks
        logger.info(f"Waiting {DEBOUNCE_WAIT_SECONDS} seconds for other hooks...")
        time.sleep(DEBOUNCE_WAIT_SECONDS)

        # Clean up stale pending requests first
        valid_count = cleanup_stale_pending_requests(pending_dir)
        logger.info(f"Found {valid_count} valid pending requests after cleanup")

        sending_flag = pending_dir / ".sending"

        # Check for stale .sending flag (older than 30 seconds)
        if sending_flag.exists():
            try:
                flag_age = time.time() - sending_flag.stat().st_mtime
                if flag_age > STALE_FLAG_TIMEOUT_SECONDS:
                    logger.warning(f"Removing stale .sending flag (age: {flag_age:.1f}s)")
                    sending_flag.unlink()
            except Exception as e:
                logger.warning(f"Failed to check/clean stale flag: {e}")

        if valid_count == 1:
            # Only this request, send email directly
            logger.info("Single request, sending email directly")
            _send_single_email(request, config, tmux_session, screen_content, tool, args, state_manager, is_dangerous)

        elif not sending_flag.exists():
            # Multiple requests, try to become the batch sender
            # Use atomic file creation to prevent race condition
            try:
                fd = os.open(str(sending_flag), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                logger.info(f"Created .sending flag atomically: {sending_flag}")

                # Get batch_sender.py path
                batch_sender_path = Path(__file__).parent.parent / "batch_sender.py"

                # Spawn batch sender in background
                try:
                    subprocess.Popen(
                        [sys.executable, str(batch_sender_path), session_id],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True
                    )
                    logger.info(f"Batch sender spawned for session {session_id}")
                except Exception as e:
                    logger.error(f"Failed to spawn batch sender: {e}")
                    # Clean up flag and fallback to single email
                    sending_flag.unlink(missing_ok=True)
                    _send_single_email(request, config, tmux_session, screen_content, tool, args, state_manager, is_dangerous)
            except FileExistsError:
                # Another process created it first
                logger.info(".sending flag already created by another process")

        else:
            # .sending flag exists, batch sender is already handling it
            logger.info(".sending flag exists, batch sender will handle this")

        print(f"Permission request {request_id} queued for approval", file=sys.stderr)
        logger.info(f"Permission request {request_id} completed successfully")

    except Exception as e:
        logger.error(f"Failed to process permission request: {e}", exc_info=True)
        print(f"[Remote System : Warning] Failed to process permission request: {e}", file=sys.stderr)

    # Exit 0 to show terminal prompt (don't auto-approve/deny)
    logger.info("Exiting hook (exit code 0)")
    sys.exit(0)


def _send_single_email(request, config, tmux_session, screen_content, tool, args, state_manager, is_dangerous=False):
    """Send a single permission request email."""
    logger.info("Sending single approval email...")
    sender = EmailSender(config.email)
    logger.info("EmailSender initialized")

    # Build tool-specific details
    tool_details = ""
    if tool == "Bash":
        command = args.get('command', '')
        description = args.get('description', '')
        if command:
            tool_details += f"Command: {command}\n"
        if description:
            tool_details += f"Description: {description}"
    elif tool in ("Write", "Edit"):
        file_path = args.get('file_path', '')
        if file_path:
            tool_details = f"File: {file_path}"
    elif tool == "Read":
        file_path = args.get('file_path', '')
        if file_path:
            tool_details = f"File: {file_path}"

    tool_details = tool_details.strip() if tool_details else ""

    expiry_time = request.expires_at.astimezone().strftime('%Y-%m-%d %H:%M:%S')

    body = f"""[CRC] Permission request #{request.id}

Time: {request.created_at.strftime('%Y-%m-%d %H:%M:%S')}
Tool: {tool}{chr(10) + tool_details if tool_details else ''}
Expires at: {expiry_time}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Current terminal content (last 100 lines)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{screen_content}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Reply yes to approve
Reply always to approve and remember choice during this session
Reply no to deny
Reply mail me to deny and communicate with Claude via email
"""

    logger.info(f"Email body length: {len(body)} characters")
    logger.info(f"Sending email to: {config.receiver_email}")

    machine_name = config.machine_name or "unknown"
    if is_dangerous:
        subject = f"🔒 [CRC] [{machine_name}] [tmux: {tmux_session}] Permission Request #{request.id} Note: ⚠️ High Risk"
    else:
        subject = f"🔒 [CRC] [{machine_name}] [tmux: {tmux_session}] Permission Request #{request.id}"
    logger.info(f"Email subject: {subject}")

    msg_id = sender.send_email(
        to=config.receiver_email,
        subject=subject,
        body=body
    )

    logger.info(f"Email sent successfully! Message ID: {msg_id}")

    request.email_thread_id = msg_id
    state_manager.save_request(request)
    logger.info(f"Request saved with ID: {request.id}")


if __name__ == "__main__":
    main()
