# Claude Remote Control V2 - 详细设计文档

> 基于 brainstorming 会议整理，2025-02-15
> 最后更新：2026-02-15

## 1. 架构概览

### 1.1 核心理念：分层协作

V2 在 V1 基础上增加 MCP 通道，与 Daemon 并行运行：

| 层级 | 组件 | 职责 |
|------|------|------|
| 生理反射层 | Daemon (V1) | 拦截高危操作，处理 `#perm_xxx` 权限审批、`#session_xxx` 会话启动 |
| 主动意识层 | MCP Server (V2 新增) | 提供 `ask_user_and_wait`，处理 `#ticket_xxx` 业务对话 |
| 认知逻辑层 | Session Start Hook | 会话启动时输出静态行为准则 |

### 1.2 关键设计决策

| 决策点 | 选择 | 理由 |
|--------|------|------|
| MCP Server 运行方式 | Claude Code MCP 配置（FastMCP） | 原生集成，Claude 直接调用 |
| 行为准则实现 | session_start hook 硬编码输出 | 简单直接，无需模板引擎依赖 |
| "mail me" 唤醒方式 | 模拟用户输入 | 最简单，明确标注来源避免混淆 |
| Presence 状态存储 | 本地文件（presence.py 自行管理） | 简单优先，无需额外环境变量配置 |
| 邮件轮询策略 | 各自独立轮询 | 简单优先，出问题再优化 |
| V1→V2 迁移策略 | 并行运行，统一 CLI 入口 | 最小化风险，无需开发期别名 |

---

## 2. 核心交互流程

### 2.1 "mail me" 握手协议（实现中）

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
- 路径：`~/.claude-remote-control/presence.json`（由 `presence.py` 自行管理，支持 `CLAUDE_REMOTE_CONTROL_STATE_DIR` 环境变量覆盖）
- 格式：
  ```json
  {
    "mode": "away",
    "updated_at": "2025-02-15T10:30:00Z"
  }
  ```

---

## 3. MCP Server 设计

### 3.1 文件结构

```
src/claude_remote_control/mcps/
├── __init__.py           # 包声明
└── remote_control.py     # FastMCP 实现，包含所有 MCP tools
```

启动命令：`python -m claude_remote_control.mcps.remote_control`

### 3.2 核心工具 `ask_user_and_wait`

```python
@mcp.tool
def ask_user_and_wait(
    question: str,              # Claude 想问用户的问题
    context: str = None,        # AI 总结的背景信息
    timeout_minutes: int = 60   # 超时时间，默认 1 小时
) -> str:
    """发送邮件并阻塞等待用户回复。"""
```

### 3.3 辅助工具 `get_presence`

```python
@mcp.tool
def get_presence() -> str:
    """获取用户当前在线状态，返回 "online" 或 "away"。"""
```

### 3.4 邮件格式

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

### 3.5 阻塞等待机制

- MCP 工具保持运行状态
- PEEK 模式轮询 IMAP（不标记已读）
- 自适应轮询：前 2 分钟每 20 秒一次，之后每 60 秒一次
- 收到匹配 `#ticket_xxx` 的回复后返回
- 超时返回错误，Claude 决定是否重试

### 3.6 适用范围约束

- **仅管理 tmux 内的 Claude Code**
- 非 tmux 启动的 Claude Code 不触发远程控制功能
- MCP 工具启动时检查 tmux 环境，非 tmux 环境返回错误提示

### 3.7 安装方式

通过 CLI 命令自动注册到 Claude Code：

```bash
# setup 流程中自动安装
claude-remote-control setup

# 或独立安装命令
claude-remote-control install-claude-plugin
```

内部调用：
```bash
claude mcp add --scope user claude-remote-control -- python -m claude_remote_control.mcps.remote_control
```

---

## 4. 邮件通道隔离

### 4.1 三通道设计

| 通道 | 标识前缀 | 处理方 | 用途 |
|------|----------|--------|------|
| Daemon 通道 | `#perm_xxx` | Daemon (V1) | 权限审批 |
| Daemon 通道 | `#session_xxx` | Daemon (V1) | 会话启动通知 |
| MCP 通道 | `#ticket_xxx` | MCP Server (V2) | 业务对话 |

### 4.2 通道隔离机制

- 各自独立轮询 IMAP（简单优先）
- 均使用 `PEEK` 模式读取（不标记已读）
- 各自只处理匹配自身前缀的邮件
- 确认处理后才标记为 `SEEN`

---

## 5. 文件结构

### 5.1 V2 新增/修改文件

```
src/claude_remote_control/
├── mcps/                       # MCP Server 目录
│   ├── __init__.py
│   └── remote_control.py       # FastMCP 实现 (ask_user_and_wait, get_presence)
├── presence.py                 # Presence 状态管理（自行管理状态目录）
├── cli.py                      # 新增 presence 命令组、install-claude-plugin、test-mcp
├── hooks/
│   └── session_start.py        # 更新：输出静态行为准则
└── email_service.py            # 更新：PEEK 模式 + mark_as_seen

tests/
├── test_presence.py
└── test_mcp_server.py
```

---

## 6. 实现优先级

1. **P0 - 核心功能** ✅
   - [x] Presence CLI 命令
   - [x] MCP Server `ask_user_and_wait` + `get_presence` 工具
   - [x] 行为准则输出（session_start hook）
   - [x] MCP 自动安装（setup + install-claude-plugin）
   - [x] PEEK 模式 + mark_as_seen

2. **P1 - 集成与测试**（实现中）
   - [ ] "mail me" 握手协议
   - [x] test-mcp 命令
   - [ ] 端到端测试

3. **P2 - 优化**
   - [ ] 邮件轮询优化（如有需要）
   - [ ] 错误处理增强
