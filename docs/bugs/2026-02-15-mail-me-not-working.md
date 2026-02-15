# Mail Me 没有触发唤醒消息

**日期：** 2026-02-15

**描述：** 用户回复 "mail me" 后，唤醒消息注入到 tmux pane 但没有实际发送（Enter 键未执行）。

**现象：**
1. 用户回复 session 启动邮件，内容写 "mail me"
2. Daemon 检测到 "mail me" 命令，调用 `_handle_mail_me`
3. 日志显示：`Injecting wake-up message to $35`
4. 用户在终端看到了 `[Remote System] User requested mail communication. Please use ask_user_and_wait.` 文字
5. 但 pane 命令未更新（还是 `claude`），说明 Enter 键没有执行

**相关代码：**
- `src/claude_remote_control/daemon.py:529` - `self.tmux.send_keys(tmux_session_id, wakeup_message, enter=True)`
- `src/claude_remote_control/tmux_controller.py:32-38` - `send_keys` 方法

**可能原因：**
1. Session attached 状态问题
2. Tmux session ID vs session 名称混淆
3. Tmux 命令格式问题

**状态：** 待调查
