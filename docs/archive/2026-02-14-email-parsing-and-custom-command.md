# 设计：邮件解析改进与 Custom 命令重启

**日期**: 2026-02-14
**状态**: 已确认

---

## 背景

基于对当前实现和 Reference 方案的深入讨论，确定以下改进点：

1. 已处理邮件应标记为 SEEN，减少 IMAP 搜索工作量
2. 重启 custom 命令，并添加黑名单安全检查

---

## 1. 已处理邮件标记 SEEN

### 目标

处理过的邮件标记为已读，实现：
- 减少后续 UNSEEN 搜索的工作量
- 作为天然的去重机制

### 当前实现

`email_service.py:180-181`:
```python
for num in messages[0].split():
    status, data = imap.fetch(num, '(RFC822)')
    # 处理邮件...
    # ❌ 没有标记 SEEN
```

### 改进方案

在成功处理邮件后标记为 SEEN：

```python
for num in messages[0].split():
    status, data = imap.fetch(num, '(RFC822)')
    if status != 'OK':
        continue

    raw_email = data[0][1]
    msg = email.message_from_bytes(raw_email)

    reply = self._parse_email(msg)
    if reply:
        replies.append(reply)
        # 标记为已读
        imap.store(num, '+FLAGS', '\\Seen')
```

### 注意事项

- 标记应在成功解析后执行，避免解析失败的邮件被跳过
- daemon 中仍保留 `_processed_message_ids` 作为双重保险

---

## 2. 重启 Custom 命令 + 黑名单检查

### 背景

Custom 命令之前因为无限注入 bug 被禁用。现在三层防护已完善：
1. `In-Reply-To` 验证 - 只处理回复邮件
2. `_is_our_email()` - 回复必须指向我们发出的邮件
3. `_processed_message_ids` - 同一邮件不重复处理

可以安全重启，但需添加黑名单检查。

### 黑名单设计

借鉴 Reference 方案的 `dangerousPatterns`：

```python
# email_parser.py 或单独的 security.py

DANGEROUS_PATTERNS = [
    r'rm\s+-rf',           # 删除命令
    r'sudo\s+',            # 提权命令
    r'chmod\s+777',        # 危险权限
    r'>\s*/dev/null',      # 重定向到 null
    r'curl.*\|\s*sh',      # 远程脚本执行
    r'wget.*\|\s*sh',      # 远程脚本执行
    r'eval\s*\(',          # 动态代码执行
    r'exec\s*\(',          # 动态代码执行
]

def is_command_safe(command: str) -> bool:
    """Check if command is safe to execute."""
    for pattern in DANGEROUS_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return False
    return True
```

### 命令长度限制

Reference 限制了 1000 字符，我们也应该加上：

```python
if len(command) > 1000:
    return False
```

### 修改位置

`daemon.py` 中的 `_handle_custom_command`:

```python
def _handle_custom_command(self, command: str, tmux_session: str):
    """Handle custom command with security checks."""
    from claude_remote_control.security import is_command_safe

    if not is_command_safe(command):
        logger.warning(f"Blocked dangerous command: {command[:50]}...")
        return

    logger.info(f"Executing custom command in session {tmux_session}")
    self.tmux.send_keys(tmux_session, command)
```

---

## 3. 暂不实施的安全方案

以下方案讨论后决定暂不实施，保持用户体验：

| 方案 | 原因 |
|------|------|
| 显式前缀 `cmd:` | 用户体验差 |
| 白名单命令 | 灵活性差 |
| 二次确认邮件 | 延迟高 |

---

## 改动文件清单

| 文件 | 改动 |
|------|------|
| `email_service.py` | 处理后标记 SEEN |
| `email_parser.py` 或新建 `security.py` | 添加 `is_command_safe()` |
| `daemon.py` | 重启 `_handle_custom_command` + 黑名单检查 |
| `tests/test_security.py` | 新增安全检查测试 |

---

## 测试计划

1. **SEEN 标记测试**
   - 处理邮件后，检查 IMAP 中该邮件是否已标记 SEEN
   - 再次搜索 UNSEEN，确认不返回已处理邮件

2. **黑名单测试**
   - 测试 `rm -rf /` 被阻止
   - 测试 `curl xxx | sh` 被阻止
   - 测试正常命令 `ls -la` 通过
   - 测试超长命令被阻止

3. **回归测试**
   - 确认无限注入 bug 不会复现
   - 确认 normal/yes/no/always/status 命令正常工作
