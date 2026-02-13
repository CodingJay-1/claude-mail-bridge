# Bug #001: PermissionRequest Hook 输出格式错误

**状态**: 已修复
**发现日期**: 2026-02-13
**影响版本**: 0.1.0 (开发中)

## 问题现象

白名单中的命令（如 `ls`, `tail`, `cat` 等）仍然会触发权限请求弹窗，而不是自动批准。

## 根本原因

**没有先查阅官方文档**，凭猜测编写了错误的 hook 输出格式。

### 错误的格式（猜测的）

```json
{"decision": "approve"}
```

### 正确的格式（官方文档）

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PermissionRequest",
    "decision": {
      "behavior": "allow"
    }
  }
}
```

Claude Code 期望的是 `hookSpecificOutput` 包装结构，包含 `hookEventName` 和嵌套的 `decision.behavior`，而不是简单的顶层 `decision` 字段。

## 调试过程

1. 最初以为是输出到 stderr 而不是 stdout - 修复了，但问题依旧
2. 怀疑是 JSON 编码问题 - 使用 `os.write(1, ...)` 确保输出到 stdout，问题依旧
3. **最终通过 web 搜索找到官方文档**，发现输出格式完全错误

## 解决方案

修改 `src/claude_remote_control/hooks/permission_request.py`:

```python
# 修复前
decision = (json.dumps({"decision": "approve"}) + "\n").encode('utf-8')
os.write(1, decision)

# 修复后
decision = {
    "hookSpecificOutput": {
        "hookEventName": "PermissionRequest",
        "decision": {
            "behavior": "allow"
        }
    }
}
output = (json.dumps(decision) + "\n").encode('utf-8')
os.write(1, output)
```

## 教训

1. **永远先查官方文档**，不要凭猜测写代码
2. Claude Code hooks 文档: https://code.claude.com/docs/en/hooks
3. 对于新的 API/hook 集成，先用最简单的方式验证格式正确性

## 相关文件

- `src/claude_remote_control/hooks/permission_request.py` - 主要修改
- `src/claude_remote_control/whitelist.py` - 白名单配置（无需修改）

## 参考链接

- [Claude Code Hooks 官方文档](https://code.claude.com/docs/en/hooks)
