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
from claude_remote_control.presence import PresenceManager
from claude_remote_control.templates import render_behavior_guidelines


def main():
    # Read hook input from stdin
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("Warning: Invalid JSON input", file=sys.stderr)
        sys.exit(0)

    # Debug: 记录收到的输入数据
    print(f"[DEBUG] SessionStart hook input: {json.dumps(input_data, indent=2)}", file=sys.stderr)

    # Get environment info
    tmux_session = os.environ.get('TMUX', '')
    working_dir = os.getcwd()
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

    # Generate session ID
    import uuid
    session_id = f"session_{uuid.uuid4().hex[:8]}"

    # Check if daemon is configured
    config_path = get_config_path()
    if not config_path.exists():
        print("Warning: claude-remote-control not configured. Run 'claude-remote-control' to setup.", file=sys.stderr)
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
            tmux_session_id=tmux.get_current_session_id(),
            started_at=datetime.now(timezone.utc)
        )

        # Check DND mode
        if session.dnd_until and session.dnd_until > datetime.now(timezone.utc):
            print("Do-not-disturb mode active, skipping email notification", file=sys.stderr)
            state_manager.save_session(session)
            sys.exit(0)

        # Send notification email
        body = f"""[Claude Remote Control] 会话启动 #{session_id}

会话 ID: {session_id}
项目: {project_name}
分支: {branch}
工作目录: {working_dir}
tmux session: {session.tmux_session}
启动时间: {session.started_at.strftime('%Y-%m-%d %H:%M:%S')}

回复 "status" 查询当前状态
回复任意内容发送命令给 Claude
"""

        machine_name = config.machine_name or "unknown"
        subject = f"[Claude Remote Control] [{machine_name}] [tmux: {session.tmux_session}]会话启动#{session_id}"

        msg_id = sender.send_email(
            to=config.receiver_email,
            subject=subject,
            body=body
        )

        session.email_thread_id = msg_id
        state_manager.save_session(session)

        print(f"Session {session_id} started, notification sent", file=sys.stderr)

    except Exception as e:
        print(f"Warning: Failed to send session notification: {e}", file=sys.stderr)

    # V2: Output behavior guidelines based on presence
    try:
        presence_manager = PresenceManager()
        presence_mode = presence_manager.get_mode()
        guidelines = render_behavior_guidelines(presence_mode)
        print(guidelines)  # Output to stdout for Claude to receive
    except Exception as e:
        print(f"Warning: Failed to load behavior guidelines: {e}", file=sys.stderr)

    # Always exit 0 to not block Claude
    sys.exit(0)


if __name__ == "__main__":
    main()
