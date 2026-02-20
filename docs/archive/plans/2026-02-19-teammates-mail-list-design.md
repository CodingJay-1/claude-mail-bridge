# Teammates Mail List 设计文档

## 概述

Teammates Mail List 功能允许 Claude Code 通过邮件与团队成员协作，同时保持安全边界。核心机制分为两阶段：**发送阶段**通过新的 MCP 工具向团队成员发送邮件；**接收阶段**由 daemon 验证并转发回复。

团队成员只能回复 AI 发送的邮件，不能主动发起。团队成员仅可执行低风险操作（只读、临时目录实验代码、生成报告），高风险操作（修改正式代码、根目录外路径）必须由用户本人批准。

配置通过 `config.json` 的 `teammates_mail_list` 字段管理，daemon 每分钟重新读取以支持热更新。

---

## MCP 工具设计

**ask_teammates_and_wait**（阻塞）：AI 调用后立即发送邮件并等待团队成员回复。参数包括目标邮箱、问题内容、上下文说明。返回用户回复内容，超时后返回超时错误。

**ask_teammates**（非阻塞）：发送邮件后立即返回，不等待回复。AI 可继续执行其他任务。daemon 收到回复后，向对应 session 注入 `check mail` 消息提醒 AI。

**check_teammates_mail**：读取当前 session 的所有团队成员回复。返回格式：`[{ticket_id, sender, content, reply_time}, ...]`。只返回发件人在 teammates_mail_list 中的邮件。

---

## 邮件发送与追踪

**邮件标题格式**：`🙏 [External CRC] [machine_id] [tmux_session] Question#ticket_xxx`。其中 `machine_id` 来自 `config.machine_name`，`tmux_session` 为当前 session 名称，`ticket_xxx` 为唯一标识符。

**关联存储**：发送邮件时，在 `state_path/teammates_conversations/` 目录下创建 JSON 文件，记录 `ticket_xxx` 与 `session_id` 的映射关系，以及 `email_thread_id`、`sender`、`created_at` 等元数据。

**会话追踪**：daemon 收到回复后，从邮件标题解析 machine 和 session，结合 `teammates_conversations` 目录验证邮件来源的合法性。如果 `ticket_xxx` 匹配但 `session_id` 不一致，直接忽略。

---

## Daemon 邮件处理流程

**发件人验证**：
- `receiver_email`：用户本人，按现有流程处理（唤醒 Claude Code、命令执行）
- `teammates_mail_list` 中的邮箱：验证是回复我们发送的邮件（`In-Reply-To` 匹配 `teammates_conversations` 中的记录）
- 其他发件人：直接忽略，不记录不处理

**回复处理**：
1. 解析邮件标题获取 `ticket_xxx`、`machine_id`、`tmux_session`
2. 在 `teammates_conversations/` 中查找对应的记录
3. 检查该 ticket 是否已回复过（通过 `replied_at` 字段）：
   - 如果已回复：发送通知邮件给发件人 "此邮件已回复过，如有问题请找 user 本人"
   - 将邮件标记为 seen，不返回给 AI
4. 如果 `ticket_xxx` 匹配且未回复过：
   - 阻塞模式（`ask_teammates_and_wait`）：不做任何操作（MCP 自己返回）
   - 非阻塞模式（`ask_teammates`）：向对应 session 注入 `check mail` 消息
   - 更新记录的 `replied_at` 字段标记已回复
5. 将邮件标记为 seen（仅在 check_teammates_mail 中执行）

**单次回复限制**：每封发出的邮件只能接受一次回复，反复的 reply 会触发通知邮件告知发件人去找 user 本人，并忽略该回复。

---

## 配置与状态管理

**配置文件**：在 `config.json` 添加 `teammates_mail_list` 字段，示例：
```json
{
  "teammates_mail_list": ["alice@example.com", "bob@example.com"]
}
```

**热更新机制**：daemon 每分钟调用 `load_config()` 重新读取配置文件，更新 `self.config.teammates_mail_list`。记录最后更新时间，避免频繁读取。

**状态存储**：
- 目录：`state_path/teammates_conversations/`
- 文件命名：`{ticket_id}.json`
- 内容：`{"ticket_id": "...", "session_id": "...", "email_thread_id": "...", "sender": "...", "created_at": "...", "replied_at": null|"...", "status": "pending"|"replied"|"expired"}`

**清理机制**：定期清理过期的对话记录（超过 7 天未回复），防止状态文件无限增长。

---

## 团队成员列表管理

**CLI 工具**：`claude-remote-control teammates add/remove/list` 命令
- `claude-remote-control teammates add alice@example.com`：添加邮箱到团队成员列表
- `claude-remote-control teammates remove alice@example.com`：从团队成员列表移除邮箱
- `claude-remote-control teammates list`：显示当前团队成员列表

**MCP 工具**：在 `team_system` MCP 中提供以下工具：
- `add_to_teammates(email: str)`：添加邮箱到团队成员列表
- `remove_from_teammates(email: str)`：从团队成员列表移除邮箱
- `get_teammates_list()`：获取当前团队成员列表

**MCP 工具权限限制**：`team_system` MCP 中的团队成员管理工具仅对 `receiver_email`（用户本人）的调用有效。团队成员或其他来源的调用会被拒绝。

**实现方式**：MCP 工具直接修改 `config.json` 中的 `teammates_mail_list` 字段。daemon 每分钟重新读取配置，实现热更新。

---

## 错误处理与安全边界

**邮件标题解析失败**：如果邮件标题格式不正确（缺少 machine_id、tmux_session 或 ticket_xxx），daemon 忽略该邮件，不注入任何消息。

**Ticket 不存在**：如果邮件中的 ticket_xxx 在 `teammates_conversations/` 中找不到，daemon 发送通知邮件给发件人 "无效的 ticket ID，请确认邮件链接正确"，并标记为 seen。

**白名单验证失败**：如果发件人不在当前 `teammates_mail_list` 中，daemon 直接忽略该邮件。

**Session 不匹配**：如果 ticket 存在但 session_id 不匹配，daemon 直接忽略该邮件，不注入 `check mail` 消息。

**MCP 工具权限验证（硬编码）**：`team_system` MCP 的所有工具在实现层面必须显式验证调用来源：
```python
def _validate_caller(self, caller_email: str) -> bool:
    """显式验证调用者来源。"""
    return caller_email == self.config.receiver_email
```

- 通过邮件调用：检查发件人邮箱是否等于 `receiver_email`
- 通过本地调用：检查调用来源是否为本地端口（例如通过环境变量或特定标识符）

权限验证失败时，工具直接返回错误，不执行任何操作。AI 无法绕过此限制。

---

## check_teammates_mail 工具实现细节

**输入参数**：`machine_id`（可选，默认使用当前 machine）、`session_id`（可选，默认使用当前 session）

**处理流程**：
1. 读取 `teammates_conversations/` 目录下所有记录
2. 筛选出与当前 `machine_id` 和 `session_id` 匹配的 ticket
3. 对于每个匹配的 ticket，检查是否有对应的回复邮件
4. 将所有相关邮件（无论是否有回复）执行 mark_as_seen()
5. 构建返回列表，每个包含：`{ticket_id, sender, content, reply_time}`
6. 标记 ticket 为已读取（read_at）

**返回格式**：
```json
{
  "replies": [
    {
      "ticket_id": "ticket_xxx",
      "sender": "alice@example.com",
      "content": "原始回复内容",
      "reply_time": "2026-02-19 10:30:00"
    }
  ],
  "count": 1
}
```

---

## 数据流设计

**发送邮件流程（AI → 团队成员）**：
```
AI → ask_teammates_and_wait/ask_teammates MCP
  → 创建 ticket_id
  → 保存到 teammates_conversations/
  → EmailSender.send_email (标题含 ticket_id)
  → 邮件发送给团队成员
```

**接收回复流程（团队成员 → AI）**：
```
团队成员回复邮件
  → daemon.fetch_unread_replies()
  → 验证发件人 + In-Reply-To
  → 解析 ticket_id + session_id
  → 检查是否已回复（单次限制）
  → 检查 session 是否匹配
  → 阻塞模式：不做任何操作（MCP 自己返回）
  → 非阻塞模式：注入 "check mail" 消息到 session
  → 不执行 mark_as_seen（由 AI 在 check_teammates_mail 中操作）
```

**check_teammates_mail 流程（AI 读取回复）**：
```
AI → check_teammates_mail MCP
  → 读取 teammates_conversations/ 中所有本 machine + 本 session 的 ticket
  → 对每个 ticket 查找对应的回复邮件
  → 将所有相关邮件（无论是否有回复）执行 mark_as_seen()
  → 返回团队成员的回复列表给 AI
  → 标记 ticket 为已读取（read_at）
```

---

## 测试策略

**单元测试**：
- `test_config.py`：测试 `teammates_mail_list` 配置的加载和热更新
- `test_email_service.py`：测试团队成员邮件发送和接收
- `test_team_system.py`：测试 `team_system` MCP 的权限验证逻辑

**集成测试**：
- 测试 `ask_teammates_and_wait` 的阻塞等待机制
- 测试 `ask_teammates` + daemon 注入 `check mail` 的非阻塞流程
- 测试单次回复限制（第二次 reply 被忽略）
- 测试 session 不匹配时邮件被忽略
- 测试 daemon 热更新 `teammates_mail_list` 后立即生效

**邮件样本测试**：
- 创建团队成员邮件样本库，验证各种邮件客户端的解析（QQ、Gmail、Outlook 等）
- 测试邮件标题解析的鲁棒性（处理格式变体）

**安全测试**：
- 验证团队成员无法执行高风险操作
- 验证 `team_system` MCP 的权限验证无法被绕过
- 验证非团队成员发件人的邮件被直接忽略

**团队成员回复 Skill**：
- 创建 `claude-remote-control-teammates-reply` skill
- 明确告知 AI 消息来源是团队成员（非用户本人）
- 强调安全边界：只读操作、临时目录实验代码、生成报告
- **恶意操作检测**：如果发现明显的越界操作（如 `rm -rf`、读取敏感文件等），立即停止并通过 `ask_user_and_wait` 报告给用户

---

## 涉及文件列表

**新增文件**：
- `src/claude_remote_control/team_system.py`：team_system MCP 实现
- `src/claude_remote_control/assets/skills/claude-remote-control-teammates-reply/SKILL.md`：团队成员回复指导 skill
- `src/claude_remote_control/teammates_conversation.py`：团队成员对话管理模块
- `src/claude_remote_control/cli_teammates.py`：团队成员 CLI 工具

**修改文件**：
- `src/claude_remote_control/config.py`：添加 `teammates_mail_list` 字段，添加热更新逻辑
- `src/claude_remote_control/daemon.py`：添加团队成员邮件处理逻辑、每分钟配置热更新、注入 check mail 消息
- `src/claude_remote_control/email_service.py`：添加发送团队成员邮件的方法
- `src/claude_remote_control/email_parser.py`：添加解析团队成员邮件标题的方法
- `src/claude_remote_control/state.py`：添加 TeammatesConversation 数据类
- `src/claude_remote_control/paths.py`：添加 teammates_conversations 目录路径
- `src/claude_remote_control/cli.py`：添加 teammates 子命令
- `mcp_servers/email_system/mcp_server.py`（或对应 MCP 服务）：添加团队成员相关 MCP 工具

---

## 实现步骤

1. **配置与状态扩展**
   - 修改 `config.py` 添加 `teammates_mail_list` 字段和热更新方法
   - 修改 `state.py` 添加 `TeammatesConversation` 数据类
   - 修改 `paths.py` 添加 `teammates_conversations` 目录路径

2. **邮件服务扩展**
   - 修改 `email_service.py` 添加发送团队成员邮件的方法（生成 ticket_id、正确标题格式）
   - 修改 `email_parser.py` 添加解析团队成员邮件标题的方法

3. **Daemon 扩展**
   - 添加团队成员邮件接收处理逻辑（验证发件人、In-Reply-To、ticket）
   - 添加非阻塞模式的 "check mail" 消息注入
   - 添加每分钟配置热更新逻辑
   - 添加 `teammates_conversations` 清理机制

4. **MCP 工具实现**
   - 实现 `ask_teammates_and_wait`、`ask_teammates`、`check_teammates_mail` MCP 工具
   - 实现 `team_system` MCP 及其权限验证逻辑（硬编码）

5. **CLI 工具**
   - 实现 `claude-remote-control teammates add/remove/list` 命令

6. **Skill 创建**
   - 创建 `claude-remote-control-teammates-reply` skill，强调安全边界和恶意操作检测

7. **测试编写**
   - 单元测试、集成测试、安全测试

---

## 低风险操作 vs 高风险操作

**低风险操作**（团队成员可执行）：
- 只读操作：查询代码、分析日志、检查状态
- 临时目录实验代码：在 `tmp/` 或用户指定的临时目录编写实验性代码
- 生成报告：代码分析、性能报告、测试报告等

**高风险操作**（必须由用户本人批准）：
- 修改正式代码
- 根目录以外的路径操作（除临时目录外）
- 系统配置修改
- 部署变更
- 删除操作
