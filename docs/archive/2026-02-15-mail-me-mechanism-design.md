# Mail Me 机制设计

> 最后更新：2026-02-15

## 概述

Mail Me 是一个通用机制，允许用户通过邮件随时发起与 AI 的对话。用户可以回复任意系统邮件（session 启动邮件或 permission 邮件），内容写 "mail me"，系统会自动注入唤醒消息到对应的 tmux session。

## 核心设计原则

1. **随时随地** - 用户可以从任何系统邮件触发 mail me
2. **简单直接** - 只需回复 "mail me"，无需复杂操作
3. **智能检测** - 系统自动判断当前屏幕状态

## 触发场景

| 场景 | 支持 | 说明 |
|------|------|------|
| 回复 session 启动邮件 → mail me | ✅ | 直接触发邮件对话 |
| 回复 permission 邮件（pending）→ mail me | ✅ | 根据屏幕状态决定是否先按 No |
| 回复 permission 邮件（已处理）→ mail me | ✅ | 直接触发邮件对话 |
| 多次回复同一封邮件 | ✅ | 每次回复都有新的 message_id |

## 处理流程

```
1. Daemon 收到邮件回复
2. 解析邮件内容，识别 "mail me" 命令
3. 通过 In-Reply-To 或 subject 匹配到对应的 entity:
   - session_xxx → 直接获取 tmux session
   - perm_xxx → 通过 request 找到对应的 tmux session
4. 注入前一刻，捕获屏幕内容：
   - 检测是否在 permission 审批页面
   - 如果是审批页面 → 先按 No，等待恢复，再注入唤醒消息
   - 如果不是审批页面 → 直接注入唤醒消息
5. 注入唤醒消息：
   "[Remote System] User requested mail communication. Please use ask_user_and_wait."
```

## 屏幕状态检测

### 检测时机
在注入唤醒消息前一刻进行检测。

### 检测方法
捕获 tmux pane 内容，查找 permission prompt 的特征模式。

### Permission Prompt 特征
可能的特征包括：
- "Claude requests permission to"
- "Allow Claude to"
- 选项列表格式 "1. Yes", "2. No", "3. Always"

### 处理逻辑

```python
def _handle_mail_me(self, entity_id: str):
    # 1. 获取 tmux session
    tmux_session_id = self._get_tmux_session_for_entity(entity_id)

    # 2. 捕获屏幕内容
    screen_content = self.tmux.capture_pane(tmux_session_id, lines=200)

    # 3. 检测是否在 permission 页面
    if self._is_permission_prompt(screen_content):
        # 找到 No 选项并注入
        option_num = self._find_option_number(screen_content, "No")
        if option_num:
            self.tmux.send_keys(tmux_session_id, option_num, enter=False)
        time.sleep(1.5)  # 等待恢复

    # 4. 注入唤醒消息
    wakeup_message = "[Remote System] User requested mail communication. Please use ask_user_and_wait."
    self.tmux.send_keys(tmux_session_id, wakeup_message, enter=True)

def _is_permission_prompt(self, screen_content: str) -> bool:
    """检测屏幕内容是否包含 permission prompt"""
    patterns = [
        "Claude requests permission",
        "Allow Claude to",
        r'\d\.\s*(Yes|No|Always)',  # 选项列表格式
    ]
    for pattern in patterns:
        if re.search(pattern, screen_content, re.IGNORECASE):
            return True
    return False
```

## 与其他组件的关系

### Daemon
- 负责检测邮件回复并解析 "mail me" 命令
- 负责屏幕状态检测和按键注入
- 负责注入唤醒消息

### MCP Server
- 提供 `ask_user_and_wait` 工具
- Claude 收到唤醒消息后调用此工具发起邮件对话

### Session Start Hook
- 注入行为准则，告知 Claude 当收到唤醒消息时应如何响应

## 邮件模板更新

### Session 启动邮件
```
[Claude Remote Control] 会话启动 #session_xxx

...

回复 "status" 查询当前状态
回复任意内容发送命令给 Claude
回复 "mail me" 通过邮件与 Claude 沟通
```

### Permission 邮件
```
[Claude Remote Control] 权限请求 #perm_xxx

...

回复 yes 批准
回复 no 拒绝
回复 always 总是批准
回复 mail me 通过邮件与 Claude 沟通
```

## 安全考虑

1. **发送者验证** - 只接受来自 `receiver_email` 的回复
2. **消息去重** - 使用 `message_id` 防止重复处理
3. **命令优先级** - "no" > "yes" > "always" > "mail me"，避免歧义

## 实现文件

- `src/claude_remote_control/daemon.py` - `_handle_mail_me`, `_is_permission_prompt`, `_get_tmux_session_for_entity`
- `src/claude_remote_control/email_parser.py` - `extract_command` 中的 mail_me 支持
- `src/claude_remote_control/hooks/session_start.py` - session 启动邮件模板
- `src/claude_remote_control/hooks/permission_request.py` - permission 邮件模板
