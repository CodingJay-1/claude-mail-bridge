---
name: claude-remote-control-wakeup
description: Use when AI receives messages starting with `[Remote System : type]`. Provides guidelines for handling system wake-up messages and email communication.
---

# Claude Remote Control 唤醒响应规范

## 概述

本 skill 定义了如何响应系统唤醒消息和进行邮件对话。当 AI 收到以 `[Remote System : type]` 开头的系统消息时，必须遵循以下规范。

## 系统消息识别

### 消息格式

系统消息采用统一格式：`[Remote System : type]`

**类型（type）定义：**
- `Wakeup` - 唤醒指令，用户通过邮件请求与 AI 沟通
- `UserRequest` - 用户请求，用户通过邮件发起的需求

### 检测方法

当终端中出现 `[Remote System :` 开头的消息时，立即识别为系统消息。

## 唤醒响应流程

### 标准流程（收到 Wakeup 消息）

当收到 `[Remote System : Wakeup]` 消息时：

1. **立即停止当前操作**
   - 停止正在执行的任何工具调用
   - 不继续处理当前任务

2. **设置用户状态为 away**
   ```bash
   mcp__presence-system__set_presence(mode="away")
   ```

3. **等待用户进一步指示**
   - 使用 `mcp__email-system__ask_user_and_wait` 询问用户
   - 或者根据消息内容执行指定操作

### 示例

```
[Remote System : Wakeup] User requested mail communication.

--- User's Email ---
继续处理上次的任务

IMPORTANT: The user is NOT at the terminal. Please set user presence to 'away'
and YOU MUST USE ask_user_and_wait for further movement.
```

**响应步骤：**
1. 停止当前操作
2. `mcp__presence-system__set_presence(mode="away")`
3. 调用 `mcp__email-system__ask_user_and_wait` 联系用户

## 邮件对话流程

### 发起邮件对话

使用 `mcp__email-system__ask_user_and_wait`：

```bash
mcp__email-system__ask_user_and_wait(
  question="问题内容",
  context="背景信息（必填）",
  timeout_minutes=120
)
```

**参数说明：**
- `question`：要问用户的问题
- `context`：**必填**。背景信息，解释为什么问这个问题、当前任务状态、已做了什么。没有背景的邮件会让用户困惑。
- `timeout_minutes`：最长等待时间（默认 120 分钟）

**⚠️ 邮件沟通最佳实践：**
- **背景是必须的**：每次邮件都必须包含足够的背景信息，让用户无需回忆上下文
- 背景应包括：当前任务、已完成的步骤、遇到的问题、为什么需要用户决策
- 示例错误：只问"选择哪个方案？"，不说明有什么方案、各自优缺点
- 示例正确："我正在实现 XXX 功能，已完成了 A 和 B。现在需要在方案1（优点...）和方案2（优点...）之间选择。你倾向于哪个？"

### 处理用户回复

收到用户回复后：
1. 根据回复内容继续执行
2. 如有新的歧义，再次发邮件询问
3. 完成任务后，可以发邮件汇报进度

### 进度汇报

完成关键节点后，可以主动发邮件汇报：
```bash
mcp__email-system__ask_user_and_wait(
  question="任务已完成，下一步？",
  context="已完成的任务摘要..."
)
```

## 常见场景

### 场景 1: 收到 mail me 唤醒

用户回复 "mail me" 后，系统会发送唤醒消息。

**AI 响应：**
1. 立即停止当前操作
2. 设置 presence 为 away
3. 发邮件询问用户需求

### 场景 2: 遇到歧义需要决策

离线模式下，遇到需要用户决策的情况。

**AI 响应：**
1. 发邮件描述情况和选项
2. 等待用户选择
3. 根据选择继续执行

### 场景 3: 完成关键节点

完成重要任务或功能后。

**AI 响应：**
1. 发邮件汇报完成情况
2. 询问下一步需求
3. 等待用户指示

## 注意事项

1. **优先级**：系统消息优先级最高，收到后立即处理
2. **不要忽略**：不要忽略任何 `[Remote System :` 开头的消息
3. **及时响应**：收到唤醒消息后立即停止当前操作
4. **状态同步**：确保 presence 状态与实际用户状态一致
