#!/usr/bin/env python3
"""Claude Code PermissionRequest hook."""
import os
import sys
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from claude_remote_control.config import load_config, get_config_path
from claude_remote_control.state import PermissionRequest, StateManager
from claude_remote_control.whitelist import is_whitelisted
from claude_remote_control.email_service import EmailSender
from claude_remote_control.tmux_controller import TmuxController


def main():
    # Read hook input
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    tool = input_data.get('tool', '')
    args = input_data.get('args', {})
    session_id = input_data.get('session_id', 'unknown')

    # Check whitelist first
    if is_whitelisted(tool, args):
        # Auto-approve
        print(json.dumps({"decision": "approve"}))
        sys.exit(0)

    # Check if configured
    config_path = get_config_path()
    if not config_path.exists():
        # Not configured, let terminal handle it
        sys.exit(0)

    try:
        config = load_config(config_path)
        state_manager = StateManager(Path.home() / ".claude-remote-control")
        tmux = TmuxController()

        # Generate request ID
        import uuid
        request_id = f"perm_{uuid.uuid4().hex[:8]}"

        # Get screen hash for validation
        tmux_session = tmux.get_current_session()
        screen_hash = tmux.get_screen_hash(tmux_session) if tmux_session else ""

        # Create request
        request = PermissionRequest(
            id=request_id,
            type="permission",
            status="pending",
            session_id=session_id,
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            screen_hash=screen_hash,
            request={
                "tool": tool,
                "command": args.get("command", ""),
                "description": args.get("description", ""),
                "cwd": os.getcwd()
            }
        )

        # Check DND mode
        session = state_manager.load_session(session_id)
        if session and session.dnd_until and session.dnd_until > datetime.now(timezone.utc):
            print("Do-not-disturb mode active, not sending email notification", file=sys.stderr)
            state_manager.save_request(request)
            # Exit without approve/deny, let terminal handle
            sys.exit(0)

        # Send approval email
        sender = EmailSender(config.email)

        body = f"""[Claude Code 权限请求] #{request_id}

时间: {request.created_at.strftime('%Y-%m-%d %H:%M:%S')}
会话: {session_id}
请求类型: {tool} 操作

命令: {args.get('command', 'N/A')}
说明: {args.get('description', 'N/A')}

回复 "approve #{request_id}" 批准
回复 "deny #{request_id}" 拒绝
"""

        msg_id = sender.send_email(
            to=config.email.user,
            subject=f"[Claude Code] 权限请求 #{request_id}",
            body=body
        )

        request.email_thread_id = msg_id
        state_manager.save_request(request)

        print(f"Permission request {request_id} sent for approval", file=sys.stderr)

    except Exception as e:
        print(f"Warning: Failed to send permission request: {e}", file=sys.stderr)

    # Exit 0 to show terminal prompt (don't auto-approve/deny)
    sys.exit(0)


if __name__ == "__main__":
    main()
