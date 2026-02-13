# Claude Remote Control - 设计文档

## 项目概述

Claude Remote Control 是一个为 Claude Code 提供远程控制能力的服务，支持：
- **远程权限审批**：不在电脑前时，通过邮件批准/拒绝权限请求
- **任务完成通知**：Claude 完成任务后发送邮件通知
- **双向控制**：回复邮件向 Claude 发送新命令
- **状态查询**：通过邮件查询当前会话状态

## 环境约束

- 服务器在中国机房，无法使用 VPN
- 服务器锁入流量（只能出不能进）
- 轮询机制是必须的（服务器主动查询外部服务）
- 用户使用 tmux 运行 Claude Code

## 技术方案

### 邮箱配置
- **邮箱服务商**: QQ 邮箱
- **发送**: SMTP (smtp.qq.com:465 SSL)
- **接收**: IMAP (imap.qq.com:993 SSL)
- **轮询间隔**: 1 分钟

### 命令注入
- **方式**: tmux send-keys
- **前提**: Claude Code 在 tmux 会话中运行，Stop 后保持等待输入状态

### 状态存储
- **格式**: JSON 文件
- **位置**: `/tmp/claude-remote/{user}/`
- **通信**: Claude hooks 写入文件，邮件服务轮询读取

### 技术栈
- **守护进程**: Python
- **邮件**: smtplib + imaplib
- **状态文件**: JSON
- **tmux 交互**: subprocess

## 架构设计

```
┌─────────────────────────────────────────────────────────┐
│                    邮件审批服务 (daemon)                  │
│  - 单一守护进程，所有用户共享                             │
│  - 每 1 分钟轮询 IMAP                                    │
│  - 处理邮件回复 → 更新状态文件 / 注入 tmux 命令           │
│  - 定时清理过期文件                                      │
└─────────────────────────────────────────────────────────┘
                           ↑
                    读取/写入状态文件
                           ↓
┌─────────────────────────────────────────────────────────┐
│              /tmp/claude-remote/{user}/                  │
│  - sessions/    会话状态                                 │
│  - requests/    权限请求                                 │
└─────────────────────────────────────────────────────────┘
                           ↑
                    Claude Code hooks 读写
                           ↓
┌─────────────────────────────────────────────────────────┐
│                    Claude Code Hooks                     │
│  - SessionStart  → 创建会话文件 + 发 Start 邮件          │
│  - PermissionRequest → 检查白名单 + 发审批邮件           │
│  - Stop  → 发完成邮件 + 更新会话状态                      │
└─────────────────────────────────────────────────────────┘
```

## 功能详解

### 1. SessionStart（会话启动）

**触发**: Claude Code 启动时

**邮件内容**:
```
主题: [Claude Code] 会话启动 #session_001

会话 ID: session_001
项目: glue-ai-resources
分支: dev
工作目录: /home/yjsun/develop/glue-ai-resources/dev
启动时间: 2025-02-13 15:00:00

回复 "status" 查询当前状态
回复任意内容发送命令给 Claude
```

### 2. PermissionRequest（权限审批）

**触发**: Claude 请求执行敏感操作时

**白名单（自动批准，不发邮件）**:

工具类：
- Read（读文件）
- Glob（搜索文件）
- Grep（搜索内容）
- Task（子任务）

命令类：
- git status / diff / log / branch
- ls / tree / cat / head / tail
- pytest / npm test / make test
- pip list / npm list

**需要邮件审批**:
- Edit / Write（修改文件）
- Bash 中的写操作
- git push / git reset / git checkout
- rm / mv / cp
- npm install / pip install

**邮件内容**:
```
主题: [Claude Code] 权限请求 #perm_abc123

[Claude Code 权限请求]
时间: 2025-02-13 15:30:00
会话: session_001
请求类型: Bash 命令执行

命令: rm -rf /tmp/*.log
说明: 清理临时日志文件

回复 "approve #perm_abc123" 批准
回复 "deny #perm_abc123" 拒绝
```

### 3. Stop（任务完成）

**触发**: Claude 完成任务时

**邮件内容**:
```
主题: [Claude Code] 任务完成 #session_001

会话 ID: session_001
项目: glue-ai-resources
执行时间: 5 分钟

--- 终端输出（最后 500 行）---
...

回复此邮件发送新命令给 Claude
```

**终端输出获取**: 使用 `tmux capture-pane` 实时截取，不存储日志文件

### 4. 状态查询

**触发**: 用户回复任意 Claude 邮件内容为 "status"

**回复内容**:
```
会话 #session_001 当前状态:
- 状态: active / waiting_permission / stopped
- 项目: glue-ai-resources
- 分支: dev
- 启动时间: 2025-02-13 15:00:00
- 待处理请求: perm_abc123 (rm -rf /tmp/*.log)
```

### 5. 双向控制

**触发**: 用户回复任务完成邮件，内容不是 "status" 或 "approve/deny"

**流程**:
```
用户回复: "继续实现登录功能"
    ↓
邮件服务解析命令
    ↓
tmux send-keys -t {session} "继续实现登录功能" Enter
    ↓
Claude 收到命令，继续工作
```

## Session 状态管理

### 状态定义

| 状态 | 说明 | 可接受操作 |
|------|------|------------|
| `active` | 正常运行中 | 审批、新命令、status |
| `waiting_permission` | 等待权限审批 | 审批（优先） |
| `stopped` | 已结束 | 拒绝所有操作，回复"会话已结束" |

### 状态流转

```
SessionStart → active
    ↓
PermissionRequest → waiting_permission
    ↓ 审批后 → active
    ↓
Stop → stopped
```

## 终端与邮件并行审批

### 流程

```
Claude 请求权限
    ↓
同时触发:
├── 终端显示 [y/n/a] 等待
└── 发送审批邮件
    ↓
用户操作（任一）:
├── 终端按键 → 更新状态文件 → 邮件回复被忽略
└── 邮件回复 → 更新状态文件 → 终端等待解除
```

### 优先级

**终端优先**：如果终端已处理，后续邮件回复忽略

### 请求有效性判断

通过状态文件判断：
```json
{
  "id": "perm_abc123",
  "status": "pending"  // pending → approved/denied → (24h后删除)
}
```

如果 status 不是 `pending`，则忽略邮件回复。

## 缓存文件管理

### 目录结构

```
/tmp/claude-remote/
├── {user}/
│   ├── sessions/
│   │   └── session_001.json      (~1KB)
│   └── requests/
│       ├── perm_abc123.json      (~1KB)
│       └── perm_def456.json
```

### 文件格式

**会话文件** (`sessions/session_001.json`):
```json
{
  "id": "session_001",
  "status": "active",
  "project": "glue-ai-resources",
  "branch": "dev",
  "working_dir": "/home/yjsun/develop/glue-ai-resources/dev",
  "tmux_session": "claude-001",
  "started_at": "2025-02-13T15:00:00Z",
  "stopped_at": null,
  "email_thread_id": "<session001@mail.qq.com>"
}
```

**请求文件** (`requests/perm_abc123.json`):
```json
{
  "id": "perm_abc123",
  "type": "permission",
  "status": "pending",
  "session_id": "session_001",
  "created_at": "2025-02-13T15:30:00Z",
  "resolved_at": null,
  "request": {
    "tool": "Bash",
    "command": "rm -rf /tmp/*.log",
    "description": "清理临时日志文件",
    "cwd": "/home/yjsun/project"
  },
  "email_thread_id": "<abc123@mail.qq.com>"
}
```

### 清理策略

| 文件类型 | 保留时间 | 清理触发 |
|----------|----------|----------|
| 请求文件 | 24 小时 | resolved 后 24 小时删除 |
| 会话文件 | 7 天 | stopped 后 7 天删除 |

### 磁盘空间估算

```
假设每天 50 个请求，每个 1KB：
  50 * 1KB * 1 天 = 50KB/天

假设每天 10 个会话，每个 1KB，保留 7 天：
  10 * 1KB * 7 = 70KB

总计：~120KB/用户/天
```

**不存储日志文件**，终端输出通过 `tmux capture-pane` 实时获取。

## 用户隔离

按系统用户隔离：
```
/tmp/claude-remote/
├── yjsun/
│   ├── sessions/
│   └── requests/
├── another_user/
│   ├── sessions/
│   └── requests/
```

## 错误处理

- **静默失败 + 日志**：邮件服务出问题时，继续运行，记录日志
- **Claude hooks 不阻塞**：发邮件失败不影响终端正常流程

## 用户可用命令（邮件回复）

| 命令 | 说明 |
|------|------|
| `approve #perm_xxx` | 批准权限请求 |
| `deny #perm_xxx` | 拒绝权限请求 |
| `status` | 查询当前会话状态 |
| `任意其他内容` | 作为新命令注入到 tmux |

## 与 Claude-Code-Remote 的对比

| 功能 | Claude-Code-Remote | Claude Remote Control |
|------|:------------------:|:---------------------:|
| 远程审批权限请求 | ❌ | ✅ 核心 |
| 任务完成通知 | ✅ | ✅ |
| 远程发送新命令 | ✅ | ✅ |
| 白名单自动批准 | ❌ | ✅ |
| 终端+邮件并行审批 | ❌ | ✅ |
| 终端优先级更高 | ❌ | ✅ |
| 会话启动通知 | ❌ | ✅ |
| 状态查询 | ❌ | ✅ |

## 配置文件示例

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
  "poll_interval": 60,
  "whitelist": {
    "tools": ["Read", "Glob", "Grep", "Task"],
    "commands": [
      "git status",
      "git diff",
      "git log",
      "git branch",
      "ls",
      "tree",
      "cat",
      "head",
      "tail",
      "pytest",
      "npm test",
      "make test",
      "pip list",
      "npm list"
    ]
  },
  "cleanup": {
    "request_retention_hours": 24,
    "session_retention_days": 7
  }
}
```
