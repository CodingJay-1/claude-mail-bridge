#!/usr/bin/env python3
"""Claude Code Stop hook."""
import os
import sys
import json
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from claude_remote_control.config import load_config, get_config_path
from claude_remote_control.state import StateManager
from claude_remote_control.email_service import EmailSender
from claude_remote_control.tmux_controller import TmuxController


def main():
    # Read hook input
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    session_id = input_data.get('session_id', 'unknown')

    config_path = get_config_path()
    if not config_path.exists():
        sys.exit(0)

    try:
        config = load_config(config_path)
        state_manager = StateManager(Path.home() / ".claude-remote-control")
        tmux = TmuxController()

        # Load session
        session = state_manager.load_session(session_id)
        if not session:
            print(f"Warning: Session {session_id} not found", file=sys.stderr)
            sys.exit(0)

        # Update session status
        session.status = "stopped"
        session.stopped_at = datetime.now(timezone.utc)
        state_manager.save_session(session)

        # Check DND mode
        if session.dnd_until and session.dnd_until > datetime.now(timezone.utc):
            print("Do-not-disturb mode active, skipping completion email", file=sys.stderr)
            sys.exit(0)

        # Get terminal output
        output = tmux.capture_pane(session.tmux_session, lines=100)
        output_lines = output.strip().split('\n')[-50:]  # Last 50 lines

        # Calculate duration
        if session.started_at:
            duration = datetime.now(timezone.utc) - session.started_at
            duration_str = f"{int(duration.total_seconds() // 60)} 分钟"
        else:
            duration_str = "未知"

        # Send completion email
        sender = EmailSender(config.email)

        body = f"""[Claude Remote Control] 任务完成 #{session_id}

会话 ID: {session_id}
项目: {session.project}
执行时间: {duration_str}

--- 终端输出（最后 50 行）---
{chr(10).join(output_lines)}

回复此邮件发送新命令给 Claude
"""

        machine_name = config.machine_name or "unknown"
        subject = f"[Claude Remote Control] [{machine_name}] [tmux: {session.tmux_session}]任务完成#{session_id}"

        sender.send_email(
            to=config.receiver_email,
            subject=subject,
            body=body,
            in_reply_to=session.email_thread_id
        )

        print(f"Session {session_id} completed, notification sent", file=sys.stderr)

    except Exception as e:
        print(f"Warning: Failed to send completion notification: {e}", file=sys.stderr)

    sys.exit(0)


if __name__ == "__main__":
    main()
