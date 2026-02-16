#!/usr/bin/env python3
"""Claude Code PermissionRequest hook."""
import os
import sys
import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from claude_remote_control.config import load_config, get_config_path
from claude_remote_control.state import PermissionRequest, StateManager
from claude_remote_control.whitelist import is_whitelisted
from claude_remote_control.email_service import EmailSender
from claude_remote_control.tmux_controller import TmuxController

# 设置详细日志
log_file = Path.home() / ".claude-remote-control" / "hook.log"
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, mode='a'),
        logging.StreamHandler(sys.stderr)
    ]
)
logger = logging.getLogger(__name__)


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

    # Debug: 记录收到的输入数据到文件
    debug_file = Path.home() / ".claude-remote-control" / "debug_hook_input.json"
    with open(debug_file, 'w') as f:
        json.dump({
            "hook_type": "PermissionRequest",
            "input_data": input_data,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }, f, indent=2)
    logger.info(f"Debug data saved to {debug_file}")

    tool = input_data.get('tool', '')
    args = input_data.get('args', {})
    session_id = input_data.get('session_id', 'unknown')

    # 尝试其他可能的字段名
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

    # Check whitelist first
    logger.info("Checking whitelist...")
    if is_whitelisted(tool, args):
        logger.info(f"Tool '{tool}' is whitelisted, auto-approving")
        # PermissionRequest hook 的正确输出格式
        # 参考: https://code.claude.com/docs/en/hooks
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
    else:
        logger.info(f"Tool '{tool}' is NOT whitelisted")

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
                # 捕获最后 150 行，保留 100 行
                screen_content = tmux.capture_pane(tmux_session, lines=150)
                # 只保留最后 100 行
                screen_lines = screen_content.strip().split('\n')[-100:]
                screen_content = '\n'.join(screen_lines)
                logger.info(f"Captured {len(screen_lines)} lines of screen content")
            except Exception as e:
                logger.error(f"Failed to capture screen: {e}")
                screen_content = "(无法捕获屏幕内容)"
        else:
            logger.warning("No tmux session, screen content will be empty")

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
            },
            tmux_session=tmux_session,  # session name for debug
            tmux_session_id=tmux_session_id  # session id for internal use
        )

        # Check DND mode
        logger.info("Checking DND mode...")
        session = state_manager.load_session(session_id)
        if session and session.dnd_until and session.dnd_until > datetime.now(timezone.utc):
            logger.info(f"DND mode active until {session.dnd_until}, not sending email")
            print("Do-not-disturb mode active, not sending email notification", file=sys.stderr)
            state_manager.save_request(request)
            # Exit without approve/deny, let terminal handle
            sys.exit(0)
        else:
            logger.info("DND mode not active")

        # Send approval email
        logger.info("Sending approval email...")
        sender = EmailSender(config.email)
        logger.info("EmailSender initialized")

        # Build tool-specific details
        tool_details = ""
        if tool == "Bash":
            command = args.get('command', '')
            description = args.get('description', '')
            if command:
                tool_details += f"命令: {command}\n"
            if description:
                tool_details += f"说明: {description}"
        elif tool in ("Write", "Edit"):
            file_path = args.get('file_path', '')
            if file_path:
                tool_details = f"文件: {file_path}"
        elif tool == "Read":
            file_path = args.get('file_path', '')
            if file_path:
                tool_details = f"文件: {file_path}"

        tool_details = tool_details.strip() if tool_details else ""

        body = f"""[Claude Remote Control] 权限请求 #{request_id}

时间: {request.created_at.strftime('%Y-%m-%d %H:%M:%S')}
工具: {tool}{chr(10) + tool_details if tool_details else ''}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
当前终端内容（最后 100 行）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{screen_content}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

回复 yes 批准
回复 no 拒绝
回复 always 总是批准（添加到白名单）
回复 mail me 拒绝并通过邮件与 Claude 沟通
"""

        logger.info(f"Email body length: {len(body)} characters")
        logger.info(f"Sending email to: {config.email.user}")

        machine_name = config.machine_name or "unknown"
        subject = f"🔒 [Claude Remote Control] [{machine_name}] [tmux: {tmux_session}]权限请求#{request_id}"
        logger.info(f"Email subject: {subject}")

        msg_id = sender.send_email(
            to=config.receiver_email,
            subject=subject,
            body=body
        )

        logger.info(f"Email sent successfully! Message ID: {msg_id}")

        request.email_thread_id = msg_id
        state_manager.save_request(request)
        logger.info(f"Request saved with ID: {request_id}")

        print(f"Permission request {request_id} sent for approval", file=sys.stderr)
        logger.info(f"Permission request {request_id} completed successfully")

    except Exception as e:
        logger.error(f"Failed to send permission request: {e}", exc_info=True)
        print(f"Warning: Failed to send permission request: {e}", file=sys.stderr)

    # Exit 0 to show terminal prompt (don't auto-approve/deny)
    logger.info("Exiting hook (exit code 0)")
    sys.exit(0)


if __name__ == "__main__":
    main()
