#!/usr/bin/env python3
"""Claude Code SessionStart hook."""
import os
import sys
import json
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from claude_remote_control.config import load_config, get_config_path
from claude_remote_control.state import Session, StateManager
from claude_remote_control.email_service import EmailSender
from claude_remote_control.tmux_controller import TmuxController
from claude_remote_control.paths import SESSION_START_LOG, ensure_dirs


def main():
    # Ensure directories exist
    ensure_dirs()

    # Read hook input from stdin
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("Warning: Invalid JSON input", file=sys.stderr)
        sys.exit(0)

    # Debug: Log received input data to stderr and dedicated file
    debug_log = SESSION_START_LOG
    debug_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "input": input_data,
        "env_cwd": os.getcwd(),  # Record os.getcwd() value for comparison
        "env_keys": list(os.environ.keys())
    }
    with open(debug_log, "a") as f:
        f.write(json.dumps(debug_entry, indent=2) + "\n---\n")
    print(f"[DEBUG] SessionStart hook input: {json.dumps(input_data, indent=2)}", file=sys.stderr)

    # Get Claude's original session_id (UUID) for reference
    claude_session_id = input_data.get('session_id', '')

    # Generate session_xxx format ID for daemon matching (like perm_xxx)
    import uuid
    session_id = f"session_{uuid.uuid4().hex[:8]}"

    # Get environment info
    # Prefer cwd field from stdin as it more accurately reflects the directory
    # where user started claude
    # See: docs/bugs/2026-02-16-session-start-cwd-and-cursor-agent.md
    tmux_session = os.environ.get('TMUX', '')
    working_dir = input_data.get('cwd') or os.getcwd()
    project_name = Path(working_dir).name

    # Get git branch if available
    import subprocess
    try:
        branch = subprocess.run(
            ['git', 'branch', '--show-current'],
            capture_output=True,
            text=True,
            cwd=working_dir
        ).stdout.strip()
    except:
        branch = 'unknown'

    # Ignore Cursor IDE new chat events - skip email notification
    # Cursor IDE sets `cursor_version` field in input_data
    if input_data.get('cursor_version'):
        print("Cursor IDE detected, skipping session notification", file=sys.stderr)
        # Still print behavior guidelines for Cursor
        guidelines = """# Claude Remote Control Installed

## Available Skills
- claude-remote-control-init: Initial behavior guidance
- claude-remote-control-wakeup: Wakeup response handling

## Quick Start
1. Get user status: mcp__presence_system__get_presence
2. Send email to communicate: mcp__email_system__ask_user_and_wait

For more details, use /claude-remote-control-init or /claude-remote-control-wakeup.
"""
        print(guidelines)
        sys.exit(0)

    # Check if daemon is configured
    config_path = get_config_path()
    if not config_path.exists():
        print("[Remote System : Warning] claude-remote-control not configured. Run 'claude-remote-control' to setup.", file=sys.stderr)
        sys.exit(0)

    try:
        config = load_config(config_path)
        state_manager = StateManager(Path.home() / ".claude-remote-control")
        tmux = TmuxController()
        sender = EmailSender(config.email)

        # Create session
        session = Session(
            id=session_id,
            status="active",
            project=project_name,
            branch=branch,
            working_dir=working_dir,
            tmux_session=tmux.get_current_session() or "unknown",
            claude_session_id=claude_session_id,
            tmux_session_id=tmux.get_current_session_id(),
            started_at=datetime.now(timezone.utc)
        )

        # Check DND mode
        if session.dnd_until and session.dnd_until > datetime.now(timezone.utc):
            print("Do-not-disturb mode active, skipping email notification", file=sys.stderr)
            state_manager.save_session(session)
            sys.exit(0)

        # Send notification email
        body = f"""[CRC] Session started #{session_id}

Session ID: {session_id}
Project: {project_name}
Branch: {branch}
Working directory: {working_dir}
tmux session: {session.tmux_session}
Started at: {session.started_at.astimezone().strftime('%Y-%m-%d %H:%M:%S')}

Reply "mail me" to communicate with Claude via email
"""

        machine_name = config.machine_name or "unknown"
        subject = f"🚀 [CRC] [{machine_name}] [tmux: {session.tmux_session}] Session Started #{session_id}"

        msg_id = sender.send_email(
            to=config.receiver_email,
            subject=subject,
            body=body
        )

        session.email_thread_id = msg_id
        state_manager.save_session(session)

        # Expire any previous active sessions for this tmux
        expired_count = state_manager.expire_sessions_for_tmux(
            session.tmux_session_id,
            session.id
        )
        if expired_count > 0:
            print(f"Expired {expired_count} previous session(s)", file=sys.stderr)

        print(f"Session {session_id} started, notification sent", file=sys.stderr)

    except Exception as e:
        print(f"[Remote System : Warning] Failed to send session notification: {e}", file=sys.stderr)

    # V2: Output behavior guidelines
    guidelines = """# Claude Remote Control Installed

## Available Skills
- claude-remote-control-init: Initial behavior guidance
- claude-remote-control-wakeup: Wakeup response handling

## Quick Start
1. Get user status: mcp__presence_system__get_presence
2. Send email to communicate: mcp__email_system__ask_user_and_wait

For more details, use /claude-remote-control-init or /claude-remote-control-wakeup.
"""
    print(guidelines)

    # Always exit 0 to not block Claude
    sys.exit(0)


if __name__ == "__main__":
    main()
