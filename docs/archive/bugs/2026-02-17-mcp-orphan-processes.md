# Bug: MCP Server 阻塞 + 无法取消长时间操作

**状态**: 调查完成，待实现解决方案
**发现日期**: 2026-02-17
**严重程度**: 高（影响核心功能）

---

## 完整 Bug 链条

### 触发场景

1. Claude Code 调用 `ask_user_and_wait` 发送邮件询问用户
2. 邮件发送成功，函数进入等待循环
3. 用户在对话中按 Ctrl+C 取消调用
4. 用户稍后调用 `set_presence` 或其他 MCP 工具
5. `set_presence` 阻塞 10 秒以上无响应
6. 用户取消 `set_presence`，收到 `AbortError`

### 根因分析

```
┌─────────────────────────────────────────────────────────────────┐
│  时间线                                                          │
│                                                                  │
│  T0: ask_user_and_wait 被调用                                   │
│      ├── 邮件发送 (ticket_d0c353b3) ✓                           │
│      └── 进入 while 循环 + time.sleep(20-60s)                   │
│                                                                  │
│  T1: 用户 Ctrl+C 取消 ask_user_and_wait                         │
│      ├── MCP 发送 notifications/cancelled                       │
│      ├── 但同步函数在 time.sleep() 中，无法响应！               │
│      └── 函数继续在后台运行...                                   │
│                                                                  │
│  T2: set_presence 被调用                                        │
│      ├── 请求发送到 MCP server                                  │
│      ├── 但 MCP server 被阻塞在 ask_user_and_wait 中           │
│      └── 请求排队等待...                                         │
│                                                                  │
│  T3: 用户等待 10 秒后 Ctrl+C 取消 set_presence                  │
│      └── 收到 AbortError                                        │
│                                                                  │
│  T4: 用户最终回复了邮件                                          │
│      ├── ask_user_and_wait 收到回复，函数完成                   │
│      └── 但结果被丢弃（调用早已被取消）                         │
└─────────────────────────────────────────────────────────────────┘
```

### 技术细节

**问题 1: 同步函数无法响应取消**

```python
# 当前实现 (同步)
@mcp.tool
def ask_user_and_wait(...):
    while time.time() - start_time < timeout:
        time.sleep(20)  # ← 无法被中断！
```

- MCP 的取消机制 (`notifications/cancelled`) 需要**协程**才能响应
- 同步函数在 `time.sleep()` 时无法处理任何事件
- 取消通知被忽略，函数继续运行

**问题 2: 单线程阻塞整个服务器**

- FastMCP 默认在单线程中处理请求
- 一个阻塞的同步工具会阻塞**所有**后续请求
- 其他工具调用（如 `set_presence`）被迫等待

**问题 3: 邮件已发送但函数未完成**

- 邮件在函数开始时就发送了
- 用户取消调用不会撤回邮件
- 用户最终回复时，函数完成但结果被丢弃

---

## 解决方案

### 设计目标

1. **阻塞 Claude Code**：AI 应该等待用户回复（这是预期行为）
2. **不阻塞 MCP Server**：其他工具调用应该能正常工作
3. **响应取消请求**：用户 Ctrl+C 时应该能中断等待

### 推荐方案: 异步实现

```python
# 修改后 (异步)
@mcp.tool
async def ask_user_and_wait(...):
    while time.time() - start_time < timeout:
        # 使用 asyncio.sleep 可以响应取消
        await asyncio.sleep(20)

        # 使用异步邮件检查
        replies = await check_replies_async()
        ...
```

**为什么异步能解决问题**：

| 方面 | 同步实现 | 异步实现 |
|------|----------|----------|
| 阻塞 Claude Code | ✓ | ✓ |
| 响应 Ctrl+C | ✗ | ✓ |
| 其他工具可用 | ✗ | ✓ |
| 取消时清理 | ✗ | ✓ |

**asyncio.sleep vs time.sleep**：
- `time.sleep(20)`：完全阻塞线程，无法响应任何事件
- `await asyncio.sleep(20)`：让出控制权，事件循环可以处理其他请求和取消通知

### 实现步骤

1. 将 `ask_user_and_wait` 改为 `async def`
2. 将 `time.sleep()` 改为 `await asyncio.sleep()`
3. 将邮件检查改为异步或在线程中执行
4. 添加取消时的清理逻辑（可选）

---

## 相关资源

- [MCP Cancellation Specification](https://modelcontextprotocol.info/specification/draft/basic/utilities/cancellation/)
- [FastMCP Async Guide](https://mcpcat.io/guides/building-mcp-server-python-fastmcp/)
- [MCP Async Tasks Blog](https://workos.com/blog/mcp-async-tasks-ai-agent-workflows)

## 相关文件

- `src/claude_remote_control/mcps/remote_control.py` - MCP server 实现

## 下一步

- [ ] 将 `ask_user_and_wait` 改为异步实现
- [ ] 测试取消功能是否正常工作
- [ ] 测试多个并发工具调用是否互不阻塞
