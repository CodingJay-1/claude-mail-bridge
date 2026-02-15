#!/usr/bin/env python3
"""Claude Code Stop hook.

Outputs a prompt to stdout for Claude to decide whether to send email.
"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from claude_remote_control.presence import PresenceManager


def main():
    # Read hook input
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    session_id = input_data.get('session_id', 'unknown')

    # Get presence mode
    try:
        manager = PresenceManager()
        presence_mode = manager.get_mode()
    except Exception:
        presence_mode = "online"  # Default to online

    # Output prompt for Claude to decide
    prompt = f"""# 会话结束提示

会话 ID: {session_id}
当前用户状态: {presence_mode}

## 判断是否需要发邮件汇报

根据任务完成情况，判断是否需要使用 ask_user_and_wait 发邮件汇报：

- 如果是简单任务、无重要变更、用户已在线参与 → 无需发邮件
- 如果是复杂任务、有重要决策、用户离线且需要知道结果 → 发邮件汇报

如需发邮件，调用示例：
```python
ask_user_and_wait(
    question="任务已完成，请查看结果...",
    context="完成了 xxx 任务，主要变更包括...",
    timeout_minutes=60
)
```
"""
    print(prompt)

    sys.exit(0)


if __name__ == "__main__":
    main()
