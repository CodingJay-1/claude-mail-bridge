# 缓存管理机制

本文档记录 `~/.claude-remote-control` 目录下的所有文件及其清理机制。

## 目录结构

```
~/.claude-remote-control/
├── config.json              # 邮件配置文件（用户手动管理）
├── presence.json            # 用户在线状态
├── processed_emails.json    # 已处理邮件 ID 记录
├── debug_hook_input.json    # Hook 输入调试文件
├── logs/                    # 【新】日志目录
│   ├── daemon.log           # 守护进程主日志（自动轮转）
│   ├── daemon.log.1/.2/.3   # 日志备份
│   ├── hook.log             # Hook 脚本日志（自动轮转）
│   ├── batch_sender.log     # 批量发送器日志（自动轮转）
│   └── session_start.log    # 会话启动日志（自动轮转）
├── sessions/                # 会话数据目录
│   └── session_xxx.json     # 每个会话的 JSON 数据
├── requests/                # 权限请求数据目录
│   └── req_xxx.json         # 每个请求的 JSON 数据
└── pending/                 # 待处理权限请求目录
    └── <session_id>/
        ├── *.json           # 待处理的权限请求
        └── .sending         # 批量处理标志文件
```

---

## 遗留文件（可删除）

以下文件是旧版本遗留的，当前代码不再写入，可以安全删除：

| 文件 | 说明 |
|------|------|
| `daemon_stdout.log` | 旧版本标准输出日志，不再使用 |
| `debug_screen.txt` | 旧版本屏幕调试文件，不再使用 |
| `daemon` | 错误的启动脚本输出，不再使用 |
| `session_start_debug.log` | 已迁移到 `logs/session_start.log` |
| `processed_emails.json.bak` | 备份文件，可删除 |

---

## 文件用途详解

### 配置文件

| 文件 | 用途 | 清理机制 |
|------|------|----------|
| `config.json` | 邮件服务器配置（SMTP/IMAP、邮箱地址、机器名称） | 无（用户手动管理） |
| `presence.json` | 用户在线状态（online/away） | 无（始终保留最新状态） |

### 日志文件（logs/）

| 文件 | 用途 | 清理机制 |
|------|------|----------|
| `logs/daemon.log` | 守护进程主日志 | RotatingFileHandler，10MB + 3 备份 |
| `logs/hook.log` | 权限请求 Hook 日志 | RotatingFileHandler，10MB + 3 备份 |
| `logs/batch_sender.log` | 批量发送器日志 | RotatingFileHandler，10MB + 3 备份 |
| `logs/session_start.log` | 会话启动日志 | RotatingFileHandler，10MB + 3 备份 |

### 调试文件

| 文件 | 用途 | 清理机制 |
|------|------|----------|
| `debug_hook_input.json` | 保存 Hook 输入用于调试 | 无（每次覆盖） |

### 数据文件

| 文件 | 用途 | 清理机制 |
|------|------|----------|
| `processed_emails.json` | 已处理邮件 ID，防止重复处理 | 限制最大 10000 条目 |

### 数据目录

| 目录 | 用途 | 清理机制 |
|------|------|----------|
| `sessions/` | 存储所有 Claude 会话信息 | 30 天后清理已停止会话 |
| `requests/` | 存储所有权限请求 | 24 小时后清理已解决的请求 |
| `pending/` | 权限请求临时存储区 | 清理空目录 + 过期 .sending 标志 |

---

## 时间常量 (`constants.py`)

```python
# 批处理相关
BATCH_TIME_WINDOW_SECONDS = 2.0      # 批处理时间窗口（秒）
BATCH_SENDER_WAIT_SECONDS = 0.5      # 批发送器等待时间（秒）
STALE_SENDING_FLAG_SECONDS = 2.0     # .sending 标志最大存活时间（秒）

# Hook 相关
DEBOUNCE_WAIT_SECONDS = 1.0          # Hook 去抖动等待时间（秒）
STALE_FLAG_TIMEOUT_SECONDS = 30      # Hook 端标志超时时间（秒）

# 数据保留
REQUEST_RETENTION_HOURS = 24         # 已解决请求保留时间（小时）
PROCESSED_EMAILS_RETENTION_DAYS = 30 # 已处理邮件 ID 最大条目数
SESSION_RETENTION_DAYS = 30          # 已停止会话保留天数

# 清理频率
CLEANUP_INTERVAL_HOURS = 24          # daemon 循环中执行清理的间隔（小时）
```

---

## 清理机制详解

### 1. 请求清理 (`daemon.py::_cleanup_expired_requests`)

**触发时机**：每次 daemon 轮询周期

**清理逻辑**：
- 扫描 `requests/*.json`
- 删除同时满足以下条件的请求：
  - `created_at` 超过 24 小时
  - `status` 为 `approved`、`denied` 或 `expired`

### 2. Pending 目录清理 (`daemon.py::_cleanup_expired_requests`)

**触发时机**：每次 daemon 轮询周期

**清理逻辑**：
- 删除空的 `pending/<session_id>/` 目录
- 删除 `.sending` 标志超过 2 秒的目录（防止死锁）

### 3. 批量发送后清理 (`batch_sender.py::cleanup_pending`)

**触发时机**：批量邮件发送完成或失败后

**清理逻辑**：
- 删除整个 `pending/<session_id>/` 目录及其内容

### 4. 日志轮转 (`logging_config.py`)

**机制**：Python `RotatingFileHandler`
- 单文件最大：10MB
- 备份数量：3 个
- 总日志空间上限：约 40MB/日志类型

### 5. 邮件 ID 清理 (`daemon.py::_cleanup_old_processed_emails`) 【新增】

**触发时机**：
- daemon 启动时
- 每 24 小时

**清理逻辑**：
- 限制 `processed_emails.json` 最大条目数为 10000

### 6. 会话清理 (`daemon.py::_cleanup_old_sessions`) 【新增】

**触发时机**：
- daemon 启动时
- 每 24 小时

**清理逻辑**：
- 扫描 `sessions/*.json`
- 删除 `status` 为 `stopped` 且 `stopped_at` 超过 30 天的会话

---

## 路径管理 (`paths.py`)

所有路径统一在 `paths.py` 中定义：

```python
from claude_remote_control.paths import (
    BASE_DIR,           # ~/.claude-remote-control
    LOGS_DIR,           # ~/.claude-remote-control/logs
    DAEMON_LOG,         # logs/daemon.log
    HOOK_LOG,           # logs/hook.log
    BATCH_SENDER_LOG,   # logs/batch_sender.log
    SESSION_START_LOG,  # logs/session_start.log
    ensure_dirs,        # 确保所有目录存在
)
```

---

## 迁移指南

如果你有旧版本的 `~/.claude-remote-control` 目录，可以执行以下清理：

```bash
# 删除遗留文件
rm -f ~/.claude-remote-control/daemon_stdout.log
rm -f ~/.claude-remote-control/debug_screen.txt
rm -f ~/.claude-remote-control/daemon
rm -f ~/.claude-remote-control/session_start_debug.log
rm -f ~/.claude-remote-control/processed_emails.json.bak

# 创建新的 logs 目录
mkdir -p ~/.claude-remote-control/logs

# 移动旧日志文件到 logs 目录（可选）
mv ~/.claude-remote-control/daemon.log* ~/.claude-remote-control/logs/ 2>/dev/null
mv ~/.claude-remote-control/hook.log* ~/.claude-remote-control/logs/ 2>/dev/null
mv ~/.claude-remote-control/batch_sender.log* ~/.claude-remote-control/logs/ 2>/dev/null
```
