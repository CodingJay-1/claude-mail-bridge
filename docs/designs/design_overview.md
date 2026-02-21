# Claude Remote Control - 架构设计文档

> 最后更新：2026-02-20

本文档描述 Claude Remote Control 项目的整体架构，帮助新团队成员快速理解系统设计。

---

## 概述

Claude Remote Control 是一个为 Claude Code 提供远程控制能力的系统，允许用户不在电脑前时通过邮件进行权限审批和双向沟通。

### 核心功能

| 功能 | 说明 |
|------|------|
| 远程权限审批 | 通过邮件批准/拒绝 Bash 命令执行 |
| 会话启动通知 | Claude 会话启动时自动发送邮件通知 |
| 双向邮件沟通 | AI 可主动发邮件与用户或团队成员沟通 |
| 用户状态管理 | 在线/离线状态，影响通知行为 |
| 团队成员协作 | AI 可与白名单团队成员通过邮件协作 |
| 勿扰模式 (DND) | 暂停邮件通知，终端手动处理 |

### 运行环境

- **服务器**：远程机房（无法使用 VPN，只能出不能进）
- **轮询机制**：必须使用 IMAP 主动轮询，无法使用推送
- **终端环境**：tmux（用于命令注入和屏幕捕获）
- **配置路径**：`~/.claude-remote-control/`

---

## 系统架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                    Claude Code (tmux session)                 │
│                                                            │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ MCP Tools (主动接口)                                  │   │
│  │ • mail_user_and_wait()      ← 阻塞等待           │   │
│  │ • ask_teammates_and_wait()  ← 团队成员等待    │   │
│  │ • ask_teammates()          ← 非阻塞               │   │
│  │ • get_presence() / set_presence()                      │   │
│  │ • add/remove/get_teammates()                        │   │
│  └──────────────────────────────────────────────────────────┘   │
│                      ↑                                     │
└──────────────────────┼──────────────────────────────────────────┘
                       │ MCP 调用
                       ↓
┌─────────────────────────────────────────────────────────────────────┐
│              Claude Remote Control Daemon                    │
│                                                            │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ IMAP 轮询 (每 30 秒)                         │  │
│  │ • fetch_unread_replies()                            │  │
│  └────────────────────────────────────────────────────────────┘  │
│                      ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ 邮件处理逻辑                                         │  │
│  │ • 权限请求回复 → 屏幕映射 → send-keys       │  │
│  │ • 团队成员回复 → 更新会话状态                   │  │
│  │ • 用户回复 → 唤醒消息注入                        │  │
│  └────────────────────────────────────────────────────────────┘  │
│                      ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ 状态文件读写                                         │  │
│  │ • sessions/          会话状态                       │  │
│  │ • requests/          权限请求                         │  │
│  │ • teammates_conversations/  团队成员对话              │  │
│  │ • presence.json       用户在线状态                     │  │
│  └────────────────────────────────────────────────────────────┘  │
│                      ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ Tmux 控制                                             │  │
│  │ • send-keys(session, keys)          注入命令/选项      │  │
│  │ • capture-pane(session, lines)    获取屏幕内容    │  │
│  └────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
                       ↑
                       ↓
┌─────────────────────────────────────────────────────────────────────┐
│              Claude Code Hooks (行为注入)                   │
│                                                            │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ SessionStart                                           │  │
│  │ • 创建会话记录                                       │  │
│  │ • 发送启动邮件                                       │  │
│  │ • 输出行为准则 (stdout)                            │  │
│  └────────────────────────────────────────────────────────────┘  │
│                                                            │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ PermissionRequest                                       │  │
│  │ • 白名单检查                                         │  │
│  │ • 创建权限请求文件                                    │  │
│  │ • 触发批量邮件发送                                   │  │
│  └────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 核心原则

### 安全第一原则

> **错误输入的后果远比漏掉输入的后果严重**

任何有歧义或不确定的情况，都应该选择保守策略——不执行、不注入错误命令。

### 时区处理原则

- **存储/比较**：统一使用 UTC 时间（`datetime.now(timezone.utc)`）
- **显示**：转换为本地时区（`.astimezone()`）

### 错误输入容忍度

| 场景 | 策略 |
|------|------|
| 无法识别的命令 | 不注入，发送指导邮件 |
| 选项数字找不到 | 不注入，记录日志 |
| 请求已过期 | 不处理，标记为 seen |
| 屏幕内容变化 | 不依赖严格 hash，使用智能匹配 |

---

## 核心组件

### 1. Daemon（守护进程）

**文件**: `src/claude_remote_control/daemon.py`

**职责**：
- 轮询 IMAP 邮箱（每 30 秒）
- 处理权限请求回复
- 处理团队成员邮件回复
- 注入命令到 tmux
- 清理过期状态文件
- 每分钟热更新配置

**关键流程**：

```
邮件到达
    ↓
验证发件人 (receiver_email 或 teammates_mail_list)
    ↓
通过 In-Reply-To 或 Subject 匹配 ID
    ↓
检查请求状态: pending && 未过期
    ↓
解析命令: yes / no / always
    ↓
┌─────────┬─────────┬─────────┐
│         │         │         │
▼                ▼                ▼
权限请求         团队成员       用户邮件
│                │                │
解析命令         更新对话状态    检测 "mail me"
│                │                │
屏幕映射         记录 replied_at   注入唤醒消息
│                │                │
send-keys        (非阻塞时)      [Remote System]...
```

**智能屏幕映射**：
- 捕获屏幕内容
- 在其中查找选项编号：`"1. Yes"` → `"1"`
- 发送对应数字（不加 Enter）
- 支持多种格式：`"1. Yes"`, `"1 Yes"`, `"(1) Yes"`, `"1) Yes"`

### 2. MCP 服务器

**位置**: `src/claude_remote_control/assets/mcps/`

#### email_system（邮件系统）

**文件**: `email_system/mcp.py`

**工具**：

| 工具 | 类型 | 说明 |
|------|------|------|
| `mail_user_and_wait()` | 异步阻塞 | 发送邮件给用户，等待回复 |
| `ask_teammates_and_wait()` | 异步阻塞 | 发送邮件给团队成员，等待回复 |
| `ask_teammates()` | 异步非阻塞 | 发送邮件给团队成员，立即返回 ticket_id |
| `check_teammates_mail()` | 异步读取 | 读取当前 session 的团队成员回复 |

**异步设计**：
- 使用 `asyncio.sleep()` 而非 `time.sleep()`
- 使用 `await asyncio.to_thread()` 执行同步 I/O
- 允许 Ctrl+C 正常取消
- 不阻塞 MCP Server，其他工具可同时使用

**邮件标题格式**：

用户邮件：`🔒 [CRC] [machine] [tmux: session]权限请求#perm_xxx`
团队成员邮件：`🙏 [External CRC] [machine] [tmux: session] Question#ticket_xxx`

#### team_system（团队管理）

**文件**: `team_system/mcp.py`

**工具**：

| 工具 | 说明 |
|------|------|
| `add_to_teammates(email)` | 添加邮箱到团队成员列表 |
| `remove_from_teammates(email)` | 从团队成员列表移除邮箱 |
| `get_teammates_list()` | 获取当前团队成员列表 |

**权限验证**（硬编码）：
- 只有 `receiver_email` 可以调用修改操作
- 通过邮件调用：验证发件人邮箱
- 通过本地调用：检查环境变量

#### presence_system（在线状态）

**文件**: `presence_system/mcp.py`

**工具**：

| 工具 | 说明 |
|------|------|
| `get_presence()` | 获取用户在线状态 (online/away) |
| `set_presence(mode)` | 设置用户在线状态 |

**状态存储**: `~/.claude-remote-control/presence.json`

### 3. Hooks（行为注入）

**位置**: `src/claude_remote_control/assets/hooks/`

#### SessionStart

**文件**: `session_start.py`

**触发**：Claude Code 会话启动时

**职责**：
1. 创建会话记录 (`sessions/session_xxx.json`)
2. 发送启动邮件给用户
3. 输出行为准则到 stdout

**行为准则内容**：
- 可用的 Skills 列表
- MCP 工具使用说明
- 远程环境提示
- "用户在线时不要发邮件"提醒

#### PermissionRequest

**文件**: `permission_request.py`

**触发**：Claude 请求执行敏感操作时

**职责**：
1. 检查白名单 → 自动批准（返回 allow）
2. 检查 DND 模式 → 不发送邮件
3. 创建权限请求文件 (`pending/{session_id}/req_xxx.json`)
4. 触发批量邮件发送

**白名单规则**：

自动批准（不发邮件）：
- Read、Glob、Grep、Task（只读操作）
- git status / diff / log / branch / show（查询操作）
- ls / tree / cat / head / tail / wc（查看操作）
- pytest / npm test / make test（测试操作）

需要审批（发邮件）：
- Edit / Write（修改文件）
- Bash 中的写操作
- git push / reset / checkout
- rm / mv / cp
- npm install / pip install

#### Stop

**文件**: `stop.py`

**触发**：Claude Code 会话结束时

**职责**：
1. 更新会话状态为 stopped
2. 输出提示，让 Claude 判断是否需要邮件汇报
3. 停止 daemon

**提示内容**：
```
会话 ID: session_xxx
当前用户状态: away/online

根据任务完成情况，判断是否需要使用 mail_user_and_wait 发邮件汇报。
```

### 4. CLI 命令

**文件**: `src/claude_remote_control/cli.py`

| 命令 | 说明 |
|------|------|
| `claude-remote-control` | 首次使用时交互式引导配置 |
| `claude-remote-control start` | 启动 daemon（前台运行） |
| `claude-remote-control stop` | 停止 daemon |
| `claude-remote-control status` | 查看当前状态 |
| `claude-remote-control dnd <duration>` | 开启勿扰模式 |
| `claude-remote-control dnd off` | 关闭勿扰模式 |
| `claude-remote-control teammates add/remove/list` | 管理团队成员列表 |

### 5. Skills（AI 行为指导）

**位置**: `src/claude_remote_control/assets/skills/`

| Skill | 说明 |
|-------|------|
| `claude-remote-control-init` | 初始行为指导，告知 AI 系统存在及可用工具 |
| `claude-remote-control-wakeup` | 唤醒响应处理，指导 AI 处理远程唤醒消息 |
| `claude-remote-control-teammates-reply` | 团队成员回复指导，定义安全边界 |

**安全边界**（团队成员）：
- ✓ 只读操作（查询代码、分析日志）
- ✓ 临时目录实验代码
- ✓ 生成报告
- ✗ 修改正式代码
- ✗ 根目录以外路径操作
- ✗ 系统配置修改
- ✗ 部署变更、删除操作

---

## 数据存储

### 目录结构

```
~/.claude-remote-control/
├── config.json                    # 邮箱配置（SMTP/IMAP、邮箱地址）
├── presence.json                  # 用户在线状态
├── processed_emails.json          # 已处理邮件 ID 防重复
├── logs/                        # 【统一】日志目录
│   ├── daemon.log               # 守护进程日志（10MB + 3 备份）
│   ├── hook.log                 # Hook 日志（10MB + 3 备份）
│   ├── batch_sender.log           # 批量发送日志（10MB + 3 备份）
│   └── session_start.log          # 会话启动日志（10MB + 3 备份）
├── sessions/                    # 会话数据
│   └── session_xxx.json
├── requests/                    # 权限请求
│   └── req_xxx.json
├── pending/                     # 待处理请求
│   └── <session_id>/
│       ├── *.json               # 待处理请求
│       └── .sending             # 批量处理标志
└── teammates_conversations/       # 团队成员对话
    └── ticket_xxx.json
```

### 配置文件结构

```json
{
  "email": {
    "smtp_host": "smtp.qq.com",
    "smtp_port": 465,
    "imap_host": "imap.qq.com",
    "imap_port": 993,
    "user": "your@qq.com",
    "password": "授权码"
  },
  "receiver_email": "your@qq.com",        // 用户本人邮箱
  "machine_name": "my-server",               // 机器名称
  "teammates_mail_list": [                 // 团队成员白名单
    "teammate1@example.com",
    "teammate2@example.com"
  ],
  "poll_interval": 30,                       // 轮询间隔（秒）
  "log_max_size_mb": 10,                     // 日志最大大小
  "log_max_backups": 3                        // 日志备份数
}
```

---

## 缓存管理机制

### 自动清理策略

| 文件/目录 | 保留策略 | 清理触发 |
|------------|----------|-----------|
| `requests/*.json` | 已解决后保留 24 小时 | daemon 轮询 |
| `pending/<session_id>/` | 清理空目录和过期 .sending | daemon 轮询 |
| `processed_emails.json` | 最大 10000 条目 | daemon 启动 + 每 24 小时 |
| `sessions/*.json` | 已停止后保留 30 天 | daemon 启动 + 每 24 小时 |
| `teammates_conversations/` | 7 天未回复 | daemon 轮询 |
| 日志文件 | 10MB + 3 备份 | RotatingFileHandler 自动轮转 |

### 时间常量

| 常量 | 值 | 说明 |
|--------|-----|------|
| `BATCH_TIME_WINDOW_SECONDS` | 2.0 | 批量请求时间窗口 |
| `MAIL_ME_RECOVERY_SECONDS` | 1.5 | mail me 后等待恢复 |
| `REQUEST_RETENTION_HOURS` | 24 | 已解决请求保留时间 |
| `PROCESSED_EMAILS_RETENTION_DAYS` | 30 | 邮件 ID 保留天数 |
| `SESSION_RETENTION_DAYS` | 30 | 已停止会话保留天数 |
| `CLEANUP_INTERVAL_HOURS` | 24 | 清理执行间隔 |

---

## 邮件处理流程

### 权限请求处理（单请求）

```
用户邮件回复
    ↓
检查 message_id 是否已处理
    ↓
验证发件人是 receiver_email
    ↓
通过 In-Reply-To 匹配请求 ID
    ↓
检查请求状态: pending && 未过期
    ↓
解析命令: yes / no / always
    ↓
┌─────────┬─────────┬─────────┐
│         │         │         │
▼                ▼                ▼
权限请求         团队成员       用户邮件
│                │                │
解析命令         更新对话状态    检测 "mail me"
│                │                │
屏幕映射         记录 replied_at   注入唤醒消息
│                │                │
send-keys        (非阻塞时)      [Remote System]...
```

### 批量权限请求处理

```
Claude 触发多个权限请求
    ↓
PermissionRequest Hook
    ├─ 检查白名单
    ├─ 创建 pending/{session_id}/req_xxx.json
    └─ 触发 batch_sender.py (sleep 0.5s)
    ↓
batch_sender.py
    ├─ 收集 2 秒内的所有请求
    ├─ 捕获屏幕内容（选项列表）
    ├─ 发送批量邮件
    │   主题包含 #batch_xxx
    │   列出所有请求详情
    └─ 移动到 requests/ 正式队列
    ↓
用户邮件回复（yes yes no）
    ↓
daemon 解析多个命令
    ↓
依次处理每个请求（间隔 0.5 秒）
```

### 团队成员邮件处理

```
AI 调用 ask_teammates(to, question)
    ↓
发送邮件: 🙏 [External CRC] [machine] [tmux: session] Question#ticket_xxx
    ↓
保存对话: teammates_conversations/ticket_xxx.json
    ↓
返回 ticket_id
    ↓
[非阻塞模式] AI 继续工作
    ↓
团队成员回复邮件
    ↓
daemon 收到回复
    ↓
验证发件人在 teammates_mail_list
    ↓
验证 In-Reply-To 匹配
    ↓
检查是否已回复（单次限制）
    ↓
更新对话: replied_at = now
    ↓
[仅非阻塞] 注入 "check mail" 消息到会话
    ↓
AI 调用 check_teammates_mail()
    ↓
返回回复列表: [{ticket_id, sender, content, reply_time}, ...]
    ↓
将邮件标记为 seen
```

### mail me 唤醒机制

```
用户回复任意邮件: "mail me"
    ↓
daemon 收到邮件
    ↓
检测 "mail me" 命令
    ↓
捕获屏幕内容
    ↓
是否在权限审批页面?
    ├─ 是: send-keys "No" → 等待 1.5 秒
    └─ 否: 跳过
    ↓
注入唤醒消息到终端
[Remote System] User requested mail communication.
Please use mail_user_and_wait.
```

---

## 安全设计

### 已有安全措施

| 措施 | 说明 |
|------|------|
| 配置文件权限 600 | 防止其他用户读取授权码 |
| 发件人验证 | 只接受 receiver_email 或 teammates_mail_list 的回复 |
| In-Reply-To 验证 | 防止伪造邮件回复 |
| 单次回复限制 | 团队成员邮件只能回复一次 |
| 过期机制 | 权限请求 2 小时后过期 |
| 白名单自动批准 | 安全操作无需邮件审批，减少干扰 |
| 严格过滤 | 任何不确定的情况不执行 |

### 恶意操作检测（团队成员）

**检测模式**：
```python
dangerous_patterns = [
    r'\brm\s+-rf',          # rm -rf 及其变体
    r':\s*rm\s+',           # : rm
    r'/etc/',               # 系统目录
    r'/root/',              # root 目录
    r'chmod\s+777',         # 修改权限
    r'/dev/null',            # 输出到 /dev/null
]
```

**响应策略**：
- 立即停止执行
- 通过 `mail_user_and_wait` 报告给用户

---

## 技术栈

| 组件 | 技术 |
|------|------|
| 守护进程 | Python 3.12+ |
| MCP 框架 | FastMCP |
| 邮件 | smtplib + imaplib (SMTP/IMAP) |
| 状态存储 | JSON 文件 |
| 日志 | logging + RotatingFileHandler |
| Tmux 控制 | subprocess (tmux capture-pane, send-keys) |
| 配置 | Python dataclass + JSON |
| 异步 | asyncio |

---

## 关键文件索引

| 文件 | 行数 | 说明 |
|------|------|------|
| `daemon.py` | ~900 | 守护进程核心逻辑 |
| `email_system/mcp.py` | ~300 | 邮件 MCP 工具 |
| `team_system/mcp.py` | ~150 | 团队管理 MCP |
| `email_parser.py` | ~150 | 邮件内容解析 |
| `email_service.py` | ~350 | 邮件发送/接收 |
| `state.py` | ~270 | 状态数据类和读写 |
| `tmux_controller.py` | ~100 | Tmux 交互封装 |
| `whitelist.py` | ~50 | 白名单检查逻辑 |
| `permission_request.py` | ~200 | 权限请求 Hook |
| `session_start.py` | ~170 | 会话启动 Hook |
| `batch_sender.py` | ~300 | 批量邮件发送 |

---

## 配置和部署

### 首次使用流程

```bash
# 1. 安装（使用 rebuild.sh 确保更新 hooks）
bash rebuild.sh

# 2. 交互式配置
claude-remote-control

# 3. 启动 daemon
claude-remote-control start
```

### Hooks 自动安装

`rebuild.sh` 会自动执行：
1. `pip install -e .` - 安装包
2. `claude mcp add ...` - 注册 MCP 服务器
3. hooks 复制到 `~/.claude/hooks/`
4. 更新 `~/.claude/settings.json` 中的 hooks 路径

### 使用方式

| 场景 | 命令 |
|------|------|
| 开发中需要审批 | `claude-remote-control start`（在另一个终端） |
| 查看状态 | `claude-remote-control status` |
| 暂停通知 | `claude-remote-control dnd 1h` |
| 恢复通知 | `claude-remote-control dnd off` |
| 管理团队成员 | `claude-remote-control teammates add/remove/list` |

---

## 常见问题

### Q: 为什么不使用邮件推送？

**A**: 服务器位于远程机房，只能主动出站连接，无法接收外部推送。必须使用 IMAP 轮询。

### Q: 如何区分权限请求和唤醒消息？

**A**: 通过邮件标题中的 ID 前缀：
- `#perm_xxx` - 权限请求
- `#session_xxx` - 会话相关
- `#ticket_xxx` - 团队成员对话
- `#batch_xxx` - 批量请求

### Q: 白名单为什么在 Hook 中实现？

**A**: 即使 daemon 未启动，Claude 也能自动批准安全操作，不阻塞工作流。

### Q: 如何防止重复处理同一邮件？

**A**: 使用 `processed_emails.json` 记录已处理的 `message_id`。

---

## 版本演进

| 版本 | 主要变化 |
|------|----------|
| v1.0 | 基础远程权限审批 |
| v2.0 | 增加会话管理、双向通信、DND 模式 |
| v3.0 | MCP 重构、异步实现、Skills 架构 |
| v3.3 | 团队成员协作功能 |

---

## 参考资料

- [FastMCP Documentation](https://mcpcat.io/guides/building-mcp-server-python-fastmcp/)
- [Python asyncio Documentation](https://docs.python.org/3/library/asyncio.html)
- 项目 README: `/home/yjsun/develop/claude_remote_control/dev/README.md`
