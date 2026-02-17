# 设计: ask_user_and_wait 异步改造

**日期**: 2026-02-17
**状态**: 待实现
**相关 Bug**: `docs/bugs/2026-02-17-mcp-orphan-processes.md`

---

## 背景

`ask_user_and_wait` 是同步阻塞函数，会导致：
1. MCP server 被阻塞，其他工具调用无法响应
2. 用户 Ctrl+C 取消时无法中断等待
3. 取消后函数仍在后台运行

## 目标

1. **保持当前用户体验**：AI 调用后完全等待用户回复
2. **不阻塞 MCP Server**：其他工具调用可以正常工作
3. **响应取消请求**：Ctrl+C 可以中断等待

## 设计

### 核心改动

**文件**: `src/claude_remote_control/mcps/remote_control.py`

```python
# Before (同步)
@mcp.tool
def ask_user_and_wait(question: str, context: Optional[str] = None,
                      timeout_minutes: int = 60) -> str:
    # 发送邮件
    sender.send_email(...)

    # 阻塞等待
    while time.time() - start_time < timeout_seconds:
        time.sleep(FAST_POLL_INTERVAL)  # ← 无法被中断
        replies = receiver.fetch_unread_replies()  # ← 同步阻塞
        ...

# After (异步)
@mcp.tool
async def ask_user_and_wait(question: str, context: Optional[str] = None,
                            timeout_minutes: int = 60) -> str:
    # 发送邮件（同步部分，快速完成）
    sender.send_email(...)

    # 异步等待
    while time.time() - start_time < timeout_seconds:
        await asyncio.sleep(FAST_POLL_INTERVAL)  # ← 可被中断
        replies = await asyncio.to_thread(receiver.fetch_unread_replies)
        ...
```

### 关键变化

| 改动点 | Before | After |
|--------|--------|-------|
| 函数定义 | `def` | `async def` |
| 等待 | `time.sleep()` | `await asyncio.sleep()` |
| 邮件获取 | 同步调用 | `await asyncio.to_thread()` |
| 标记已读 | 同步调用 | `await asyncio.to_thread()` |

### 取消行为

```
用户 Ctrl+C
    ↓
MCP notifications/cancelled
    ↓
asyncio 抛出 CancelledError
    ↓
函数退出，AI 收到取消错误
    ↓
AI 可以继续对话
```

**不做清理**：
- 邮件已发送，不撤回（预期行为）
- 无需释放资源
- 用户回复被取消的邮件时，不会有响应

## 测试计划

| 场景 | 预期结果 |
|------|----------|
| 正常调用 + 用户回复 | AI 收到回复内容 |
| 正常调用 + 超时 | 抛出 TimeoutError |
| 调用中 Ctrl+C 取消 | AI 收到取消错误，可继续对话 |
| 取消后再调用其他工具 | 立即响应，不阻塞 |
| 取消后再次调用 ask_user_and_wait | 正常工作 |
| 多个会话同时调用 | 互不阻塞 |

## 改动范围

- **文件**: `src/claude_remote_control/mcps/remote_control.py`
- **改动量**: 约 20 行代码
- **风险**: 低（核心逻辑不变，只是异步包装）

## 不改动的部分

- `EmailReceiver` 类保持同步
- 邮件发送逻辑不变
- daemon 处理逻辑不变
