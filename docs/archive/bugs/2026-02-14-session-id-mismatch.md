# Bug: Session ID 不匹配导致权限请求处理失败

**日期:** 2026-02-14
**状态:** 已修复
**严重程度:** 高 (核心功能完全无法工作)

## 问题描述

用户回复邮件 "yes" 批准权限请求后，daemon 日志显示：
```
ERROR - Cannot find session 5acbce47-dc96-496c-98af-67a01877126c for request perm_xxx
```

## 调试过程

### 1. 初步假设（错误）

最初以为是智能选项映射的问题，因为之前修改了 `_handle_yes` 的逻辑。

### 2. 日志分析

查看日志发现智能选项映射实际上是**正常工作**的：
```
✓ MATCH: Found in requests!
MATCH by subject!
=== _handle_yes called with request_id: perm_5013a830 ===
Processing request: perm_5013a830, status: pending
ERROR - Cannot find session 5acbce47-dc96-496c-98af-67a01877126c
```

正确的 request_id 被传递了，但 session 查找失败。

### 3. 追踪 session_id 来源

检查 `permission_request.py` 第 56 行：
```python
session_id = input_data.get('session_id', 'unknown')
```

这个 `session_id` 是 **Claude Code 传入的内部 session ID**（UUID 格式），例如 `5acbce47-dc96-496c-98af-67a01877126c`。

### 4. 检查 session_start hook

检查 `session_start.py` 第 47 行：
```python
session_id = f"session_{uuid.uuid4().hex[:8]}"  # 例如: session_b93e83aa
```

我们的 session ID 格式是 `session_xxx`。

### 5. 发现根本原因

**两套完全不同的 ID 系统：**

| 来源 | ID 格式 | 示例 |
|------|---------|------|
| Claude Code 内部 | UUID | `5acbce47-dc96-496c-98af-67a01877126c` |
| 我们的 session_start | session_xxx | `session_b93e83aa` |

这两个 ID 完全没有关联！

### 6. 发现 request 已包含 tmux 信息

查看 request 文件：
```json
{
  "tmux_session": "skills",
  "tmux_session_id": "$35"
}
```

**Request 里已经保存了所需的 tmux 信息，根本不需要查 session！**

## 修复方案

修改 `daemon.py` 中的 `_handle_yes`、`_handle_no`、`_handle_always` 方法：

**修复前：**
```python
# Get tmux session id
session = self.state_manager.load_session(request.session_id)
if not session:
    logger.error(f"Cannot find session {request.session_id} for request {request.id}")
    return

tmux_session_id = session.tmux_session_id
if not tmux_session_id:
    tmux_session_id = session.tmux_session
```

**修复后：**
```python
# Get tmux session id directly from request (no need to look up session)
tmux_session_id = request.tmux_session_id
if not tmux_session_id:
    logger.info(f"No tmux_session_id in request, using tmux_session name: {request.tmux_session}")
    tmux_session_id = request.tmux_session

logger.info(f"Using tmux_session_id: {tmux_session_id} (from request)")
```

## 验证结果

修复后日志显示：
```
Using tmux_session_id: $35 (from request)
Capturing screen from tmux session: $35
Captured 5946 characters of screen content
Found 'Yes' option number: 1
Sending option 1 to tmux session $35
Approved request perm_50ec0efe
```

## 教训

1. **不要假设 ID 关联** - 不同系统可能使用不同的 ID 格式，需要验证它们是否真的关联
2. **检查已有数据** - 在添加复杂的查找逻辑前，先检查需要的数据是否已经存在
3. **日志是关键** - 详细的日志帮助快速定位问题所在
4. **系统性调试** - 使用 systematic-debugging 方法，追踪数据流找到根本原因

## 相关文件

- `src/claude_remote_control/daemon.py` - 主要修复
- `src/claude_remote_control/hooks/permission_request.py` - session_id 来源
- `src/claude_remote_control/hooks/session_start.py` - session 创建
- `src/claude_remote_control/state.py` - Session 和 PermissionRequest 数据结构
