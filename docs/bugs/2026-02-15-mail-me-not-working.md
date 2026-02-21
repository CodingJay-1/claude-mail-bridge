# Mail Me 没有触发唤醒消息

**日期：** 2026-02-15

**描述：** 用户回复 "mail me" 后，唤醒消息注入到 tmux pane 但没有实际发送（Enter 键未执行）。

**现象：**
1. 用户回复 session 启动邮件，内容写 "mail me"
2. Daemon 检测到 "mail me" 命令，调用 `_handle_mail_me`
3. 日志显示：`Injecting wake-up message to $35`
4. 用户在终端看到了 `[Remote System] User requested mail communication. Please use mail_user_and_wait.` 文字
5. 但 pane 命令未更新（还是 `claude`），说明 Enter 键没有执行

**相关代码：**
- `src/claude_remote_control/daemon.py:529` - `self.tmux.send_keys(tmux_session_id, wakeup_message, enter=True)`
- `src/claude_remote_control/tmux_controller.py:32-38` - `send_keys` 方法

## 根因分析

**根本原因：** 当文本和 Enter 键在同一个 `tmux send-keys` 命令中发送时，claude CLI 将 Enter 解释为换行符（newline），而不是提交命令。

原代码：
```python
def send_keys(self, session: str, keys: str, enter: bool = True) -> bool:
    cmd = ['tmux', 'send-keys', '-t', session, keys]
    if enter:
        cmd.append('Enter')  # Enter 与文本一起发送
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.returncode == 0
```

这会生成命令：`tmux send-keys -t $35 "some text" Enter`

在某些交互式程序（如 claude CLI）中，这种方式发送的 Enter 会被当作普通换行处理，而不是"提交"。

## 解决方案

将文本和 Enter 键分开发送，中间添加小延迟（100ms）：

```python
def send_keys(self, session: str, keys: str, enter: bool = True) -> bool:
    # 1. 先发送文本
    cmd = ['tmux', 'send-keys', '-t', session, keys]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error(f"send_keys failed to send text: {result.stderr}")
        return False

    if enter:
        # 2. 添加延迟，确保程序准备好接收 Enter
        time.sleep(0.1)
        # 3. 单独发送 Enter
        cmd_enter = ['tmux', 'send-keys', '-t', session, 'Enter']
        result = subprocess.run(cmd_enter, capture_output=True, text=True)
        if result.returncode != 0:
            logger.error(f"send_keys failed to send Enter: {result.stderr}")
            return False

    return True
```

**状态：** 已修复

**修复提交：** (待填写)
