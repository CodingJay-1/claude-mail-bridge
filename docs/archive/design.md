# Claude Remote Control - 设计文档

## 核心原则

> **错误输入的后果远比漏掉输入的后果严重，拒绝任何有可能的错误输入！**

在设计任何过滤、审批逻辑时，宁可漏掉（不处理、让终端继续等待），也不要产生错误的输入（重复批准、错误批准）。任何有歧义或不确定的情况，都应该选择保守策略——不执行。

### 时间处理原则

- **存储/比较**：统一使用 UTC 时间（`datetime.now(timezone.utc)`）
- **显示**：转换为本地时区（`.astimezone()`）

理由：全球旅行用户不会产生时区混乱，内部逻辑一致，用户体验友好。

## 项目概述

Claude Remote Control 是一个为 Claude Code 提供远程控制能力的服务，支持：
- **远程权限审批**：不在电脑前时，通过邮件批准/拒绝权限请求
- **会话启动通知**：Claude 会话启动时发送邮件通知
- **任务完成判断**：会话结束时提示 Claude 判断是否需要发邮件汇报
- **双向控制**：回复邮件向 Claude 发送新命令
- **状态查询**：通过邮件查询当前会话状态
- **勿扰模式**：暂停邮件通知，终端手动处理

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

### Session 管理
- **tmux session 获取**: 通过环境变量 `$TMUX` 自动检测当前 tmux session
- **备用方案**: `tmux display-message -p '#{session_name}'`

### 状态存储
- **格式**: JSON 文件
- **位置**: `/tmp/claude-remote/{user}/`
- **通信**: Claude hooks 写入文件，邮件服务轮询读取

### IPC 通信
- **方式**: Unix socket
- **位置**: `/tmp/claude-remote-{user}.sock`
- **用途**: CLI 与 daemon 通信

### 技术栈
- **守护进程**: Python CLI
- **邮件**: smtplib + imaplib
- **状态文件**: JSON
- **tmux 交互**: subprocess
- **IPC**: Unix socket

## 架构设计

```
┌─────────────────────────────────────────────────────────┐
│              claude-remote-control CLI                   │
│  Commands: start | stop | status | dnd <duration>       │
└─────────────────────────────────────────────────────────┘
                           │
                    Unix Socket IPC
                           ↓
┌─────────────────────────────────────────────────────────┐
│                    邮件审批服务 (daemon)                  │
│  - 前台运行，tmux 中可见日志                              │
│  - 每 1 分钟轮询 IMAP                                    │
│  - 处理邮件回复 → 更新状态文件 / 注入 tmux 命令           │
│  - 定时清理过期文件                                      │
│  - 从状态文件恢复未处理请求                              │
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
│  - PermissionRequest → 白名单判断 + 发审批邮件           │
│  - Stop → 输出提示，让 Claude 判断是否发邮件汇报          │
│                                                          │
│  白名单逻辑在 hook 中实现，自动批准，不依赖 daemon        │
└─────────────────────────────────────────────────────────┘
```

## CLI 命令

### 命令列表

| 命令 | 说明 |
|------|------|
| `claude-remote-control` | 交互式引导配置（首次使用） |
| `claude-remote-control start` | 启动 daemon（前台运行） |
| `claude-remote-control stop` | 停止 daemon |
| `claude-remote-control status` | 查看当前状态 |
| `claude-remote-control dnd <duration>` | 开启勿扰模式，如 `dnd 1h`、`dnd 30m` |
| `claude-remote-control dnd off` | 关闭勿扰模式 |

### 启动检查

启动 daemon 时会检查：
1. hooks 是否已配置 → 未配置则失败并提示
2. 配置文件是否存在 → 不存在则进入交互式引导

## 目录结构

```
~/.claude-remote-control/         # 统一管理目录
├── config.json                   # 邮箱配置（权限 600）
├── daemon.log                    # 日志文件，最大 10MB
├── sessions/                     # 会话状态
│   └── session_001.json
├── requests/                     # 权限请求
│   └── perm_abc123.json
└── daemon.sock                   # Unix socket (IPC)
```

**设计说明**：
- 所有数据统一在 `~/.claude-remote-control/` 下管理
- 不再使用 `/tmp` 目录，避免临时文件被清理的问题
- `config.json` 包含敏感信息（授权码），权限必须为 600

## 安全考虑

### 已有安全措施

| 措施 | 说明 |
|------|------|
| 配置文件权限 600 | 防止其他用户读取授权码 |
| 发件人验证 | 只接受配置邮箱的回复 |
| 严格过滤请求 | 宁可漏掉也不错误执行 |
| SSL/TLS | SMTP/IMAP 使用加密连接 |

### 潜在风险与对策

| 风险 | 级别 | 对策 |
|------|------|------|
| 状态文件被读取 | 中 | 目录权限 700，文件权限 600 |
| Unix socket 被访问 | 中 | Socket 权限限制，仅当前用户可访问 |
| 邮件内容泄露 | 低 | 邮件本身不加密，敏感命令需用户自行判断 |
| tmux 会话劫持 | 低 | 需要有系统访问权限，属于系统层面问题 |
| 状态文件竞争 | 低 | 使用文件锁或原子写入 |

### 不在范围内的风险

- 服务器被入侵：属于系统安全问题
- 邮箱账号被盗：属于邮箱安全问题
- 网络中间人攻击：SSL/TLS 已保护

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
tmux session: claude-dev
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

> 白名单逻辑在 hook 脚本中实现，即使 daemon 未启动也能正常工作。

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

回复 yes 批准
回复 no 拒绝
回复 always 总是批准（添加到白名单）
```

**审批后反馈**:
- 成功：不发邮件
- 失败：发送失败通知邮件

### 3. Stop（任务完成判断）

**触发**: Claude 会话结束时

**行为**: 输出提示给 Claude，让 Claude 自己判断是否需要发邮件汇报

**输出内容**:
```markdown
# 会话结束提示

会话 ID: session_001
当前用户状态: away

## 判断是否需要发邮件汇报

根据任务完成情况，判断是否需要使用 ask_user_and_wait 发邮件汇报：

- 如果是简单任务、无重要变更、用户已在线参与 → 无需发邮件
- 如果是复杂任务、有重要决策、用户离线且需要知道结果 → 发邮件汇报
```

**设计说明**: 不自动发邮件，避免邮件过多。由 Claude 根据任务重要性和用户状态智能判断。

### 4. 状态查询

**触发**: 用户回复任意 Claude 邮件内容为 "status"

**回复内容**:
```
会话 #session_001 当前状态:
- 状态: active / waiting_permission / stopped
- 项目: glue-ai-resources
- 分支: dev
- 启动时间: 2025-02-13 15:00:00
- 勿扰模式: 剩余 45 分钟 / 未开启
- 待处理请求: perm_abc123 (rm -rf /tmp/*.log)
```

### 5. 双向控制

**触发**: 用户回复会话邮件，内容不是 "status" 或 "yes/no/always"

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

## 勿扰模式

### 开启方式

通过 CLI 命令：
```
claude-remote-control dnd 30m   # 30 分钟
claude-remote-control dnd 1h    # 1 小时
claude-remote-control dnd 2h    # 2 小时
```

### 关闭方式

```
claude-remote-control dnd off
```

### 勿扰期间行为

| 场景 | 行为 |
|------|------|
| 白名单操作 | 自动批准（不发邮件） |
| 非白名单操作 | 终端等待用户手动审批（不发邮件） |
| 会话启动 | 不发邮件 |

### 状态存储

会话文件新增字段：
```json
{
  "dnd_until": "2025-02-13T18:00:00Z"  // null 表示未开启
}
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
Stop → 输出提示（Claude 判断是否发邮件）
```

### 权限请求处理

- **Hook 不阻塞**：PermissionRequest hook 发邮件后立即退出，让终端显示审批提示
- **有效期 2 小时**：请求文件 `expires_at = now + 2h`，过期后忽略邮件回复
- **顺序处理**：多个权限请求按顺序审批，前一个批准后才处理下一个
- **状态恢复**：daemon 重启后从状态文件恢复未处理的请求

## 终端与邮件并行审批

### 流程

```
Claude 请求权限
    ↓
PermissionRequest hook 执行
├── 检查白名单 → 返回 approve（自动批准）
└── 非白名单:
    ├── 创建请求文件 (status: pending, expires_at: now+2h)
    ├── 发送审批邮件（勿扰期间不发）
    └── 立即退出 → 终端显示选项菜单

用户操作（任一）:
├── 终端按键 → Claude Code 处理 → 请求结束
└── 邮件回复 "yes/no/always" → daemon:
    ├── 检查 status == pending && expires_at > now
    ├── 捕获当前 tmux 屏幕内容
    ├── 查找关键字对应的选项数字（智能映射）
    │   ├── 找到 → tmux send-keys 数字（不加 Enter） → 审批通过/拒绝
    │   └── 未找到 → 记录日志，不做操作
    └── 更新状态文件
```

### 请求有效性判断（严格过滤）

遵循核心原则"错误输入的后果远比漏掉输入的后果严重"，daemon 处理邮件回复时进行严格检查：

**必须全部满足才处理邮件回复**：
1. `status == pending` — 请求未被处理过
2. `expires_at > now` — 请求未过期（2 小时有效期）
3. 智能选项映射成功 — 在屏幕中找到对应关键字

**任何一项不满足 → 忽略邮件回复，不做任何操作**

> **注意**: 屏幕哈希检查已被移除，因为它过于严格导致邮件回复经常失败。现在依靠 `is_pending()` 和 `processed_message_ids` 防止重复处理。详见 `docs/plans/2026-02-14-smart-option-mapping-design.md`。

## 邮件关联机制

### 双重保障

1. **主题 ID**：邮件主题包含唯一 ID，如 `#perm_abc123`
2. **In-Reply-To 头**：利用邮件标准线程机制，回复自动关联

### 发件人验证

只接受来自配置文件中指定邮箱的回复，其他发件人的邮件被忽略。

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
└── daemon-{user}.sock            # Unix socket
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
  "tmux_session": "claude-dev",
  "tmux_session_id": "$35",
  "started_at": "2025-02-13T15:00:00Z",
  "stopped_at": null,
  "dnd_until": "2025-02-13T18:00:00Z",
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
  "expires_at": "2025-02-13T17:30:00Z",
  "screen_hash": "a1b2c3d4e5f6...",
  "tmux_session": "claude-dev",
  "tmux_session_id": "$35",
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

**字段说明**：
- `tmux_session`: tmux session 名称（用于 debug）
- `tmux_session_id`: tmux session ID（如 `$35`，用于内部通信）
- `screen_hash`: ~~已弃用~~（保留用于兼容性，但不再检查）

> **注意**: 屏幕哈希检查已被移除，因为它过于严格。现在使用智能选项映射来确保正确的操作。
- 用户在终端操作后，顶部内容变化，hash 不同，邮件回复被忽略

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
~/.claude-remote-control/          # 每个用户独立目录
├── yjsun/
│   ├── config.json
│   ├── sessions/
│   └── requests/
├── another_user/
│   ├── config.json
│   ├── sessions/
│   └── requests/
```

每个用户独立运行自己的 daemon 进程。

## 日志管理

- **输出位置**：统一写入 `~/.claude-remote-control/daemon.log`
- **原则**：尽量少 print，所有日志集中到 daemon.log
- **大小限制**：10MB，超出后滚动
- **格式**：时间戳 + 级别 + 消息

## 邮件内容解析

### 问题

邮件回复可能包含干扰内容：
- 邮件客户端自动添加的签名（如 "Sent from my iPhone"）
- HTML 格式内容
- 引用原文（如 "On ... wrote:", "> ..."）

直接注入 tmux 会导致 Claude 困惑。

### 解析规则

1. **只读取 text/plain 部分**，忽略 HTML
2. **剔除邮件引用头**：
   - 匹配 `On .* wrote:` 及其后内容
   - 匹配以 `>` 开头的引用行
3. **剔除签名**：
   - 识别 `-- ` 分隔符（标准签名分隔符）
   - 分隔符后的内容全部剔除
4. **提取有效内容**：
   - 剩余内容去除首尾空白
   - 空内容则忽略

### 示例

```
原始邮件:
---
yes

On Thu, Feb 13, 2025 at 3:00 PM, Claude <noreply@claude.com> wrote:
> [Claude Code] 权限请求 #perm_abc123
> ...
--
Sent from my iPhone

解析后: "yes"
```

## Daemon 与 Tmux 通道

明确两个独立通道：

| 通道 | 命令 | 用途 |
|------|------|------|
| **Control Channel** | `tmux send-keys` | 注入选项数字或用户命令 |
| **Observation Channel** | `tmux capture-pane` | 获取终端内容，智能查找选项 |

### Control Channel

```
tmux send-keys -t $35 '2'          # 选择选项 2（不加 Enter）
tmux send-keys -t $35 '用户命令' Enter  # 注入命令
```

### Observation Channel

```
tmux capture-pane -t $35 -p -S -50  # 获取 50 行用于查找选项
```

### Control Channel

```
tmux send-keys -t {session} 'y' Enter   # 批准
tmux send-keys -t {session} 'n' Enter   # 拒绝
tmux send-keys -t {session} '用户命令' Enter  # 注入命令
```

### Observation Channel

```
tmux capture-pane -t {session} -p -S -10 | head -10  # 获取 top10 行用于 hash 计算
tmux capture-pane -t {session} -p -S -100            # 获取更多内容用于任务完成邮件
```

## 错误处理

### daemon 错误
- **静默失败 + 日志 + 终端警告**：邮件服务出问题时，继续运行，记录日志并在终端显示警告

### hook 错误
- **终端警告 + 日志**：发邮件失败不影响终端正常流程，但在终端显示警告
- **不阻塞 Claude Code**：hook 失败不阻止 Claude 继续工作

### daemon 未启动
- 白名单操作：自动批准（逻辑在 hook 中）
- 非白名单操作：终端正常等待用户手动审批
- 终端显示警告：daemon 未运行

## 首次使用流程

1. 运行 `claude-remote-control`
2. 检测无配置文件 → 进入交互式引导
3. 提示输入：
   - 邮箱地址（发送通知和接收回复）
   - SMTP/IMAP 配置（或选择预设模板如 QQ 邮箱）
   - 授权码
4. 自动安装 hooks 到 `~/.claude/settings.json`
5. 生成配置文件到 `~/claude-remote-control/config.json`，权限设为 600
6. 提示用户可以运行 `claude-remote-control start`

## 用户可用命令（邮件回复）

### 命令列表

| 关键词 | 说明 | 优先级 |
|--------|------|--------|
| `no` | 拒绝权限请求 | 最高 |
| `yes` | 批准权限请求（单次） | 中 |
| `always` | 批准权限请求 + 后续类似操作自动批准 | 低 |
| `status` | 查询当前会话状态 | - |
| 其他内容 | 作为新命令注入到 tmux | - |

### 关键字匹配规则

采用**关键字匹配 + 优先级**：邮件内容包含关键词即触发对应指令。

**优先级顺序：no > yes > always**

- 包含 `no` → 拒绝最新 pending 请求（最高优先级）
- 包含 `yes` → 批准最新 pending 请求
- 包含 `always` → 批准 + 设置 always allow
- 包含 `status` → 返回状态查询
- 都不包含 → 作为命令注入 tmux

**智能选项映射**：当用户回复 "yes" 或 "no" 时，daemon 会：
1. 捕获当前 tmux 屏幕内容
2. 在屏幕中查找关键字对应的选项数字（如 "2. Yes" → 数字 2）
3. 发送对应数字（不加 Enter 键）

**注意**：
- 用户回复 "no yes" 只会执行 `no`（优先级更高）
- 系统会自动找到正确的选项数字，适应动态菜单变化

## 与 Claude-Code-Remote 的对比

| 功能 | Claude-Code-Remote | Claude Remote Control |
|------|:------------------:|:---------------------:|
| 远程审批权限请求 | ❌ | ✅ 核心 |
| 会话启动通知 | ❌ | ✅ |
| 任务完成判断（智能） | ❌ | ✅ |
| 远程发送新命令 | ✅ | ✅ |
| 白名单自动批准 | ❌ | ✅ |
| 终端+邮件并行审批 | ❌ | ✅ |
| 终端优先级更高 | ❌ | ✅ |
| 状态查询 | ❌ | ✅ |
| 勿扰模式 | ❌ | ✅ |
| CLI 控制 | ❌ | ✅ |
| daemon 崩溃恢复 | ❌ | ✅ |

## 配置文件示例

**位置**: `~/claude-remote-control/config.json`
**权限**: 600

```json
{
  "crc_email": {
    "smtp_host": "smtp.qq.com",
    "smtp_port": 465,
    "imap_host": "imap.qq.com",
    "imap_port": 993,
    "user": "your@qq.com",
    "password": "授权码"
  },
  "trusted_senders": ["your@qq.com"],
  "poll_interval": 60,
  "log_file": "~/.local/share/claude-remote/daemon.log",
  "log_max_size_mb": 10,
  "cleanup": {
    "request_retention_hours": 24,
    "session_retention_days": 7
  }
}
```

## 通知邮件触发场景总结

| 场景 | 发邮件 | 说明 |
|------|:------:|------|
| SessionStart | ✅ | 除非勿扰模式 |
| PermissionRequest（白名单） | ❌ | 自动批准 |
| PermissionRequest（非白名单） | ✅ | 除非勿扰模式 |
| 权限审批失败 | ✅ | 通知用户 |
| Stop（任务完成） | ⚠️ | Claude 判断是否需要 |
