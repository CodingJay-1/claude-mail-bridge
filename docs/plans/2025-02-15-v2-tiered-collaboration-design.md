# Claude Remote Control V2 - 详细设计文档

> 基于 brainstorming 会议整理，2025-02-15

## 1. 架构概览

### 1.1 核心理念：分层协作

V2 在 V1 基础上增加 MCP 通道，与 Daemon 并行运行：

| 层级 | 组件 | 职责 |
|------|------|------|
| 生理反射层 | Daemon (V1) | 拦截高危操作，处理 `#perm_xxx` 权限审批、`#session_xxx` 会话启动 |
| 主动意识层 | MCP Server (V2 新增) | 提供 `ask_user_and_wait`，处理 `#ticket_xxx` 业务对话 |
| 认知逻辑层 | Hooks 注入 (V2 新增) | 根据 presence 状态动态注入行为准则 |

### 1.2 关键设计决策

| 决策点 | 选择 | 理由 |
|--------|------|------|
| MCP Server 运行方式 | Claude Code MCP 配置 | 原生集成，Claude 直接调用 |
| Claude Skill 实现 | Hooks 注入 | 动态生成，可结合 presence 状态调整 |
| "mail me" 唤醒方式 | 模拟用户输入 | 最简单，明确标注来源避免混淆 |
| Presence 状态存储 | 本地文件 | 简单优先 |
| 邮件轮询策略 | 各自独立轮询 | 简单优先，出问题再优化 |
| V1→V2 迁移策略 | 并行运行 | 最小化风险 |

---

## 2. 核心交互流程

### 2.1 "mail me" 握手协议

当用户在审批邮件中选择 `mail me` 时，触发 Daemon → MCP 通道切换：

1. 用户回复审批邮件时选择 `mail me`
2. Daemon 扫描屏幕，找到 `No` 对应的数字并注入
3. 等待 1.5s 恢复 REPL
4. Daemon 注入标注文本：
   ```
   [Remote System] User requested email communication via "mail me".
   Please summarize current context and use ask_user_and_wait to contact user.
   ```
5. Claude 识别后调用 MCP 工具发起邮件对话

### 2.2 Presence 状态管理

```bash
claude-remote-control presence set away   # 离开
claude-remote-control presence set online # 在线
claude-remote-control presence get        # 查询
```

**状态文件**：
- 路径：`${CLAUDE_REMOTE_CONTROL_STATE_DIR}/presence.json`（默认 `~/.claude_remote_control/`）
- 格式：
  ```json
  {
    "mode": "away",
    "updated_at": "2025-02-15T10:30:00Z"
  }
  ```

---

## 3. MCP Server 设计

### 3.1 核心工具 `ask_user_and_wait`

```python
def ask_user_and_wait(
    question: str,              # Claude 想问用户的问题
    context: str = None,        # AI 总结的背景信息
    timeout_minutes: int = 60   # 超时时间，默认 1 小时
) -> str:
    """
    发送邮件并阻塞等待用户回复。
    返回用户回复内容，或超时抛出异常。
    """
```

### 3.2 邮件格式

**主题**（与现有格式统一）：
```
[Claude Remote Control] [machine name] [tmux: session name] Question xxx #ticket_xxx
```

**正文**：
```
## 背景
{context}

## 问题
{question}

---
请直接回复此邮件，系统会自动将您的回复传递给 Claude。
```

### 3.3 阻塞等待机制

- MCP 工具保持运行状态
- PEEK 模式轮询 IMAP（不标记已读）
- 收到匹配 `#ticket_xxx` 的回复后返回
- 超时返回错误，Claude 决定是否重试

### 3.4 适用范围约束

- **仅管理 tmux 内的 Claude Code**
- 非 tmux 启动的 Claude Code 不触发远程控制功能
- MCP 工具启动时检查 tmux 环境，非 tmux 环境返回错误提示

---

## 4. Hooks 行为准则注入

### 4.1 模板文件

**路径**：`src/claude_remote_control/templates/behavior_guidelines.md.j2`

```jinja2
# Claude Remote Control V2 行为准则

当前用户状态: {{presence_mode}}

{% if presence_mode == "away" %}
## 离线行为准则（用户不在终端前）
- 涉及逻辑歧义或关键进度时，**必须**调用 ask_user_and_wait 发邮件
- **禁止**在终端等待用户输入（不能"干等"）
- 收到 `[Remote System] User requested email communication` 提示时，**第一优先级**调用 ask_user_and_wait
{% else %}
## 在线行为准则
- 可在终端直接与用户交互
- 复杂问题仍可选择发邮件
{% endif %}

## 通用准则
- 禁止在未收到权限或用户回复前猜测输入
- 理解 Daemon 处理权限数字，MCP 处理自然语言对话
```

### 4.2 Hook 逻辑

**文件**：`src/claude_remote_control/hooks/session_start.py`

1. 从 `CLAUDE_REMOTE_CONTROL_STATE_DIR` 获取状态目录
2. 读取 `${STATE_DIR}/presence.json`
3. 使用 Jinja2 渲染模板
4. 输出到 stdout（Claude 自动接收）

---

## 5. 邮件通道隔离

### 5.1 三通道设计

| 通道 | 标识前缀 | 处理方 | 用途 |
|------|----------|--------|------|
| Daemon 通道 | `#perm_xxx` | Daemon (V1) | 权限审批 |
| Daemon 通道 | `#session_xxx` | Daemon (V1) | 会话启动通知 |
| MCP 通道 | `#ticket_xxx` | MCP Server (V2) | 业务对话 |

### 5.2 通道隔离机制

- 各自独立轮询 IMAP（简单优先）
- 均使用 `PEEK` 模式读取（不标记已读）
- 各自只处理匹配自身前缀的邮件
- 确认处理后才标记为 `SEEN`

---

## 6. 文件结构

### 6.1 新增文件

```
src/claude_remote_control/
├── mcp_server.py                    # MCP Server 实现
├── templates/
│   └── behavior_guidelines.md.j2    # 行为准则模板
└── hooks/
    └── session_start.py             # 更新：注入行为准则

tests/
├── test_mcp_server.py               # MCP Server 测试
└── test_hooks_injection.py          # Hook 注入测试
```

### 6.2 修改文件

| 文件 | 修改内容 |
|------|----------|
| `cli.py` | 新增 `presence` 命令组 |
| `hooks/session_start.py` | 读取 presence 状态，渲染并注入模板 |
| `config.py` | 支持 `CLAUDE_REMOTE_CONTROL_STATE_DIR` 环境变量 |
| `pyproject.toml` | V2 开发期间添加 `claude-remote-control-v2` 入口点 |

### 6.3 V2 开发约束

- CLI 使用别名 `claude-remote-control-v2`
- 避免干扰生产环境的 V1 系统
- 开发完毕后统一改回 `claude-remote-control`
- 状态文件、配置文件可与 V1 共用（presence 状态是共享的）

---

## 7. 实现优先级

1. **P0 - 核心功能**
   - [ ] Presence CLI 命令
   - [ ] MCP Server `ask_user_and_wait` 工具
   - [ ] Hooks 行为准则注入

2. **P1 - 集成与测试**
   - [ ] "mail me" 握手协议
   - [ ] 端到端测试
   - [ ] 文档更新

3. **P2 - 优化**
   - [ ] 邮件轮询优化（如有需要）
   - [ ] 错误处理增强
