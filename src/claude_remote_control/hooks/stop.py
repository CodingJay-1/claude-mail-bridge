#!/usr/bin/env python3
"""Claude Code Stop hook.

Uses stderr + exit code 2 to send message to Claude for decision making.
Only triggers when user is away (offline mode).
"""
import sys
import json
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from claude_remote_control.presence import PresenceManager
from claude_remote_control.paths import HOOK_LOG, ensure_dirs

# Ensure directories exist
ensure_dirs()

# Setup logging
log_file = HOOK_LOG
logging.basicConfig(
    filename=str(log_file),
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    logger.info("=" * 60)
    logger.info("Stop hook triggered")
    logger.info("=" * 60)

    # Read hook input
    try:
        input_data = json.load(sys.stdin)
        logger.info(f"Received input data: {json.dumps(input_data, indent=2)}")
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error: {e}")
        sys.exit(0)

    session_id = input_data.get('session_id', 'unknown')
    stop_hook_active = input_data.get('stop_hook_active', False)
    logger.info(f"Session ID: {session_id}")
    logger.info(f"stop_hook_active: {stop_hook_active}")

    # If this is a loop (Claude already responded to stop hook), exit silently
    if stop_hook_active:
        logger.info("stop_hook_active is True, exiting to prevent loop")
        sys.exit(0)

    # Get presence mode
    try:
        manager = PresenceManager()
        presence_mode = manager.get_mode()
        logger.info(f"Presence mode: {presence_mode}")
    except Exception as e:
        logger.error(f"Error getting presence mode: {e}")
        presence_mode = "online"  # Default to online

    # If user is online, no need to prompt - exit silently
    if presence_mode == "online":
        logger.info("User is online, exiting silently")
        sys.exit(0)

    # User is away, use stderr + exit code 2 to send message to Claude
    # This will make Claude continue responding and decide whether to send email
    logger.info("User is away, sending prompt to Claude via stderr + exit code 0 (testing)")

    prompt = f"""# 会话结束提示

会话 ID: {session_id}
当前用户状态: {presence_mode}

## 判断是否需要发邮件汇报

根据任务完成情况，判断是否需要使用 MCP 工具 ask_user_and_wait 发邮件汇报：

- 如果是用户已在线参与 → 无需发邮件
- 如果是复杂任务、有重要决策、用户离线且需要知道结果 → 发邮件汇报
- 如果用户跟你说了“回来了”、“back”、“online” -> 设置presence_mode为online
- 如果用户跟你说了“我走了”、“下线了”、“away”、“offline” -> 设置presence_mode为away

## MCP 工具调用
ask_user_and_wait 是 MCP tool（mcp__claude-remote-control__ask_user_and_wait），直接通过工具调用：
- question: 汇报内容或问题
- context: 任务背景（可选）
- timeout_minutes: 等待时间（可选，默认120分钟）

"""

    # Use stderr + exit code 2 to send message to Claude
    print(prompt, file=sys.stderr)
    logger.info("Prompt sent via stderr, exiting with code 2")
    sys.exit(2)


if __name__ == "__main__":
    main()
