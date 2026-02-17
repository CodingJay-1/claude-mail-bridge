# MCP 异步设计原理

## 为什么转向异步？

在同步实现中，我们发现了以下问题：

1. **无法正常 Ctrl+C 取消**：当 `ask_user_and_wait` 在 `time.sleep()` 中等待时，用户按 Ctrl+C 无法中断等待
2. **阻塞整个 MCP Server**：同步函数占用线程，导致其他工具调用（如 `set_presence`）无法响应
3. **取消请求被忽略**：MCP 发送 `notifications/cancelled`，但同步函数无法响应

**问题复现场景**：
```
1. 调用 ask_user_and_wait 发送邮件
2. 函数进入 time.sleep() 等待
3. 用户 Ctrl+C 取消
4. MCP 发送取消通知，但函数在 sleep 中无法响应
5. 函数继续运行，MCP Server 被阻塞
6. 其他工具调用（set_presence）无响应
```

**解决方案**：将同步函数改为异步实现，使用 `asyncio.sleep()` 代替 `time.sleep()`，这样可以在 await 点响应取消请求。

---

## 核心概念：阻塞 vs 让出控制权

```
┌─────────────────────────────────────────────────────────────────┐
│  同步 time.sleep(20)                                            │
│                                                                  │
│  线程 ──▶ [==== 完全被占用 20 秒 ====] ──▶ 继续                  │
│           ↑                                                      │
│           线程被锁死，无法处理任何其他事情                        │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  异步 await asyncio.sleep(20)                                   │
│                                                                  │
│  线程 ──▶ [让出控制权] ──▶ 事件循环处理其他任务 ──▶ [恢复] ──▶ 继续│
│           ↑                    ↑                                 │
│           函数暂停        20秒后回来继续                          │
└─────────────────────────────────────────────────────────────────┘
```

## 为什么对调用者是"阻塞"的？

```
┌─────────────────────────────────────────────────────────────────┐
│  Claude Code 的视角                                              │
│                                                                  │
│  AI: "我调用 ask_user_and_wait()"                               │
│      ↓                                                           │
│  MCP Client: 发送请求，等待响应...                               │
│      ↓                                                           │
│  [AI 停在这里，不能继续对话] ←── 这就是"阻塞"的效果              │
│      ↓                                                           │
│  (收到回复 或 超时)                                              │
│      ↓                                                           │
│  AI: 收到结果，继续对话                                          │
└─────────────────────────────────────────────────────────────────┘
```

**关键点**：`async def` 函数在 `await` 时，**从调用者角度看仍然是等待返回**，只是内部实现方式不同。

## 为什么不阻塞 MCP Server？

```
┌─────────────────────────────────────────────────────────────────┐
│  MCP Server 内部 (单线程事件循环)                                │
│                                                                  │
│  Event Loop:                                                     │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ Task 1: ask_user_and_wait                                   ││
│  │   状态: await asyncio.sleep(20) ──→ 暂停，让出控制权        ││
│  │                                                              ││
│  │ Task 2: set_presence ──→ 可以执行！ ✓                       ││
│  │                                                              ││
│  │ Task 3: get_presence ──→ 可以执行！ ✓                       ││
│  │                                                              ││
│  │ ... 20秒后 ...                                               ││
│  │                                                              ││
│  │ Task 1: 恢复执行，检查邮件                                   ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

## 代码对比

```python
# ❌ 同步版本 - 阻塞整个 MCP Server
@mcp.tool
def ask_user_and_wait():
    send_email()
    while not timeout:
        time.sleep(20)              # ← 线程完全停止，无法响应其他请求
        replies = fetch_replies()   # ← 线程被占用
        if reply:
            return reply

# ✅ 异步版本 - 不阻塞 MCP Server
@mcp.tool
async def ask_user_and_wait():
    send_email()
    while not timeout:
        await asyncio.sleep(20)                      # ← 让出控制权
        replies = await asyncio.to_thread(fetch)     # ← 在线程池执行
        if reply:
            return reply
```

## 关键机制：asyncio.to_thread

```
┌─────────────────────────────────────────────────────────────────┐
│  await asyncio.to_thread(sync_function)                         │
│                                                                  │
│  1. 主事件循环让出控制权                                         │
│  2. 在线程池中启动一个工作线程执行同步操作                       │
│  3. 主事件循环可以处理其他任务 (set_presence, get_presence)     │
│  4. 工作线程完成后，结果返回给主事件循环                         │
│  5. async 函数从 await 点恢复                                    │
└─────────────────────────────────────────────────────────────────┘
```

## 取消机制

```
┌─────────────────────────────────────────────────────────────────┐
│  Ctrl+C 取消流程                                                │
│                                                                  │
│  1. 用户在对话中按 Ctrl+C                                        │
│      ↓                                                           │
│  2. Claude Code 发送 MCP notifications/cancelled                │
│      ↓                                                           │
│  3. asyncio 在下一个 await 点抛出 CancelledError                │
│      (可能是 asyncio.sleep() 或 asyncio.to_thread())            │
│      ↓                                                           │
│  4. 函数退出，AI 收到 "操作被取消" 的错误                        │
│      ↓                                                           │
│  5. AI 可以继续对话，其他 MCP 工具可以正常使用                   │
└─────────────────────────────────────────────────────────────────┘
```

## 总结

| 视角 | 同步版本 | 异步版本 |
|------|----------|----------|
| **调用者 (Claude Code)** | 等待返回 | 等待返回（相同体验）|
| **MCP Server** | 被阻塞，无法处理其他请求 | 可以处理其他请求 ✓ |
| **Ctrl+C 取消** | 无法响应 | 可以响应 ✓ |

## 最佳实践

1. **长时间等待操作**：使用 `await asyncio.sleep()` 而不是 `time.sleep()`
2. **同步 I/O 操作**：使用 `await asyncio.to_thread()` 包装
3. **快速同步操作**：可以保持同步（如发送邮件，<1秒）
4. **工具函数定义**：使用 `async def` 而不是 `def`

## 参考资料

- [MCP Cancellation Specification](https://modelcontextprotocol.info/specification/draft/basic/utilities/cancellation/)
- [FastMCP Documentation](https://mcpcat.io/guides/building-mcp-server-python-fastmcp/)
- [Python asyncio Documentation](https://docs.python.org/3/library/asyncio.html)
