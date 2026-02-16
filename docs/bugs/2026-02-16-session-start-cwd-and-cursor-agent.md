# Bug: SessionStart hook 工作目录错误 + Cursor Agent 意外邮件

## 状态

**部分已修复，待调查 Cursor Agent 机制**

## 发现时间

2026-02-16

## 问题描述

用户收到一封意外的会话启动邮件：

```
主题: [Claude Remote Control] [jay@141] [tmux: skills]会话启动#session_988f1c93

会话 ID: session_988f1c93
项目: .claude
工作目录: /home/yjsun/.claude  ← 错误！预期是 /home/yjsun/develop/claude_remote_control/dev
tmux session: skills
启动时间: 2026-02-15 16:10:26
```

**两个违和点：**
1. 工作目录显示为 `~/.claude` 而不是预期的项目目录 ✅ 已修复
2. 邮件触发不在预期（用户没有手动启动 session）⏳ 待调查

## 已验证的事实

### 1. 工作目录问题 ✅ 已修复

**原因：** `session_start.py` 使用 `os.getcwd()` 而不是 stdin 中的 `cwd` 字段。

**修复：**
```python
# 修复后:
working_dir = input_data.get('cwd') or os.getcwd()
```

### 2. 时区显示问题 ✅ 已修复（非 bug）

**现象：** 邮件显示的启动时间与邮箱时间戳差 8 小时。

**原因：** 存储用 UTC 时间，显示时未转换为本地时区。

**修复：**
```python
# 显示时转换为本地时区
启动时间: {session.started_at.astimezone().strftime('%Y-%m-%d %H:%M:%S')}
```

**设计原则：** 参见 `docs/design.md` - 时间处理原则
- 存储/比较：UTC
- 显示：本地时区

### 3. Task tool 子代理不触发 SessionStart hook

**已验证：** 使用 Task tool 启动的子代理（subagent_type="general-purpose"）不会触发 SessionStart hook，不会发送邮件。

### 4. Cursor Agent 相关发现

- session_988f1c93 的 transcript 路径在 `~/.cursor/projects/.../agent-transcripts/`
- Cursor IDE 复用了用户的 `~/.claude/settings.json` hooks 配置
- Cursor 触发了 **Stop hook**（日志中有 `cursor_version: "2.4.37"`），但**未找到** SessionStart 记录

## 待调查问题

1. **Cursor Agent 是否会触发 SessionStart hook？**
   - 如果会，为什么 hook.log 中没有记录？
   - 如果不会，session 文件和邮件是怎么产生的？

2. **`agent_type` 字段的作用？**
   - Changelog 说：`Added 'agent_type' to SessionStart hook input, populated if '--agent' is specified`
   - 但没有实际验证过子代理场景下是否有这个字段

## 修复计划

### 第一阶段 ✅ 已完成

- [x] 验证 Task tool 子代理不触发 SessionStart hook
- [x] 修正 `session_start.py` 使用 stdin 的 `cwd` 字段
- [x] 修正邮件显示时间为本地时区
- [x] 添加 debug 日志记录完整 input_data

### 第二阶段 ⏳ 待调查

- [ ] 确认 Cursor Agent 触发 SessionStart 的机制
- [ ] 确定如何区分 Cursor Agent（检查 transcript_path？agent_type？）

## 相关文件

- `src/claude_remote_control/hooks/session_start.py`
- `~/.claude-remote-control/sessions/session_988f1c93.json`
- `~/.claude/debug/` 目录
- `~/.claude-remote-control/hook.log`
- `~/.claude-remote-control/session_start_debug.log`
