# Bug: 连续多权限请求无法正常处理

**状态**: 已实现，待测试
**发现日期**: 2026-02-16
**实现日期**: 2026-02-16
**严重程度**: 高

## 问题描述

当 Claude Code 在一次 API turn 中请求多个需要权限的工具时，会同时触发多个 PermissionRequest hook，导致：
1. 用户收到多封权限请求邮件
2. 终端只显示一个权限对话框
3. 用户回复邮件时，操作可能与屏幕显示的请求不匹配

## 复现场景

```
1. Claude 决定执行 3 个需要权限的操作（如 Bash、Write、Edit）
2. 模型在一个 API 响应中请求这 3 个工具
3. Claude Code 开始处理：
   - 触发 hook → 发送邮件 A
   - 触发 hook → 发送邮件 B
   - 触发 hook → 发送邮件 C
4. 终端只显示第一个/最新的对话框
5. 用户收到 3 封邮件，困惑应该回复哪封
```

## 根因分析

### Claude Code 权限请求机制

根据 [GitHub Issue #12176](https://github.com/anthropics/claude-code/issues/12176) 的分析：

1. **工具请求**: 模型可以在一次响应中请求多个工具
2. **Hook 触发**: 异步执行，可能与 UI 渲染竞争
3. **UI 显示**: 逐个显示权限对话框
4. **执行顺序**: 工具按顺序执行（即使请求是并行的）

关键代码（来自 Claude Code cli.js）：
```javascript
case "ask": {
  // 1. Dialog IMMEDIATELY added to UI state
  A((U) => [...U, { /* dialog config */ }]);

  // 2. Hook executes ASYNCHRONOUSLY in parallel
  (async () => {
    // hook logic
  })();

  return; // <-- Returns immediately without waiting!
}
```

### 当前系统问题

当前 `daemon.py` 的处理逻辑：
1. 收到邮件回复 → 匹配到对应请求 ID
2. 捕获当前屏幕内容
3. 在屏幕中查找 "Yes/No" 选项
4. 发送选项号

**问题**: 屏幕内容可能与邮件对应的请求不一致，导致操作错配。

## 影响范围

- **用户体验**: 收到多封邮件时不知道回复哪封
- **操作安全**: 可能批准/拒绝错误的请求
- **系统可靠性**: 无法保证邮件-屏幕的一致性

## 相关资源

- [GitHub Issue #12176: PermissionRequest Hook Race Condition](https://github.com/anthropics/claude-code/issues/12176)
- [Claude Code Permissions Documentation](https://code.claude.com/docs/en/permissions)
- [Claude Code Agent Loop Deep Dive](https://kotrotsos.medium.com/claude-code-internals-part-2-the-agent-loop-5b3977640894)

## 解决方案

### 采用方案：Hook 自行判断 + 批量发送

**核心思路**：Hook 写入请求后等待 1 秒，自行判断是否需要发送合并邮件。

### 实现设计

```
┌─────────────────────────────────────────────────────┐
│  Hook (permission_request.py)                       │
│                                                      │
│  1. 写入请求到 pending/{session_id}/{request_id}.json│
│  2. sleep 1 秒（等待其他 hook）                       │
│  3. 检查情况：                                       │
│     - 只有 1 个请求 → 自己发送邮件                    │
│     - 多个请求 + 无 .sending 标记 →                  │
│       创建 .sending 标记，启动批处理进程              │
│     - 多个请求 + 有 .sending 标记 → 直接退出          │
└─────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────┐
│  批处理进程 (batch_sender.py)                        │
│                                                      │
│  1. 等待 1 秒（确保所有请求都写完）                    │
│  2. 收集所有 pending 请求                             │
│  3. 发送合并邮件（列出所有请求）                       │
│  4. 移动请求到正式队列 requests/                      │
│  5. 清理 pending/ 和 .sending 标记                   │
└─────────────────────────────────────────────────────┘
```

### 代码示例

```python
# permission_request.py (Hook)
def main():
    # ... 现有逻辑 ...

    # 1. 写入请求
    save_request(request)

    # 2. 等待其他 hook
    time.sleep(1)

    # 3. 检查情况
    pending_count = count_pending_requests(session_id)
    sending_flag = Path(f"pending/{session_id}/.sending")

    if pending_count == 1:
        # 只有我一个，直接发送
        send_email(request)
    elif not sending_flag.exists():
        # 多个请求，我是第一个发现者
        sending_flag.touch()
        subprocess.Popen([sys.executable, "batch_sender.py", session_id])
    # else: 别人已启动批处理，直接退出
```

```python
# batch_sender.py
def main(session_id):
    time.sleep(1)  # 确保所有请求都写完

    requests = collect_pending_requests(session_id)
    send_batch_email(requests)
    move_to_requests_queue(session_id)
    cleanup_pending(session_id)
```

### 邮件格式

```
[CRC] 批量权限请求 (3 项)

以下操作等待您的批准：

1. Bash: npm run build
   说明: 构建项目

2. Write: src/config.ts
   文件: /home/user/project/src/config.ts

3. Edit: package.json
   文件: /home/user/project/package.json

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
当前终端内容（最后 100 行）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
...

回复 yes → 批准所有
回复 no → 拒绝所有
回复 always → 批准所有并加入白名单
```

### 方案优点

1. **不额外消耗资源**：不需要 daemon 轮询 pending 目录
2. **Hook 最多等待 1 秒**：响应及时
3. **只发送一封邮件**：避免用户困惑
4. **实现简单**：使用文件标记处理竞态

### 需要修改的文件

- [ ] `permission_request.py` - 添加等待和判断逻辑
- [ ] `batch_sender.py` - 新建批处理发送脚本
- [ ] `daemon.py` - 修改邮件回复处理逻辑（支持批量批准）
- [ ] 邮件模板 - 支持多请求列表格式

## 下一步

- [ ] 实现 batch_sender.py
- [ ] 修改 permission_request.py
- [ ] 修改 daemon.py 处理批量回复
- [ ] 测试多请求场景
