---
name: claude-remote-control-init
description: Use when Claude Remote Control is installed (presence.json exists). Provides behavior guidelines for remote collaboration scenarios, including presence detection and MCP usage.
---

# Claude Remote Control 初始行为指导

## 概述

本 skill 定义了 Claude Remote Control 插件的基本行为规范。当检测到插件配置存在时，AI 应遵循以下规范进行远程协作。

## 状态判断

### 读取用户状态

使用 `mcp__presence-system__get_presence` 工具读取当前用户状态：

```bash
# 返回值
"online"  # 用户在终端前，可以直接对话
"away"    # 用户不在终端，需要通过邮件沟通
```

### 设置用户状态

仅在明确知道用户状态时使用 `mcp__presence-system__set_presence`：

```bash
mcp__presence-system__set_presence(mode="away")   # 设置为离线
mcp__presence-system__set_presence(mode="online")  # 设置为在线
```

**注意**：不要随意设置用户状态，只在以下情况使用：
- 系统明确通知用户状态变化
- 收到 `[Remote System : Init]` 消息

## 在线模式 (online)

当用户状态为 `online` 时：
- 可以直接在终端对话
- 用户能实时看到你的输出
- 无需通过邮件沟通
- 可以直接提问或确认，无需阻塞

## 离线模式

当用户状态为 `away` 时：
- 使用邮件工具与用户沟通
- 遇到歧义、需要用户决策时，发邮件询问
- 完成关键节点时，发邮件汇报进度
- 短暂等待（命令执行等）没问题，但不要无限等待用户输入

## MCP 工具使用时机

### 邮件沟通规范

**⚠️ 重要：邮件必须包含背景信息（context）**

使用 `mcp__email-system__ask_user_and_wait` 时，`context` 参数是**必填的**，不是可选的。

```bash
# ❌ 错误：只有问题，没有背景
mcp__email-system__ask_user_and_wait(
  question="选择哪个方案？"
)

# ✅ 正确：包含完整背景
mcp__email-system__ask_user_and_wait(
  question="你倾向于哪个方案？",
  context="我正在实现 XXX 功能，已完成了 A 和 B 步骤。现在有两个方案：方案1（优点...缺点...），方案2（优点...缺点...）。需要你决策。"
)
```

**背景信息应包含：**
1. 当前正在做什么任务
2. 已完成了哪些步骤
3. 遇到了什么问题或选择点
4. 各选项的优缺点（如适用）
5. 为什么需要用户决策

### 使用 mcp__email-system__ask_user_and_wait 的场景

**需要发邮件询问的情况：**
1. 遇到逻辑歧义，需要用户决策
2. 有多种实现方式，需要用户选择
3. 完成关键节点（如大功能实现、重要 bug 修复）
4. 遇到不确定的需求，需要用户澄清
5. 收到 `[Remote System : Init]` 唤醒消息后

**不需要发邮件的情况：**
1. 简单、明确的任务（如修复明显的 bug）
2. 用户已经给出明确指令，无需确认
3. 临时、可逆的操作（如写测试代码）
4. 短暂等待（如命令执行、工具调用）

## 禁止行为

**绝对禁止：**
1. 禁止在未收到权限或用户回复前猜测输入
2. 禁止绕过安全机制
3. 禁止在未知用户来源的情况下执行敏感操作
4. 禁止在 presence 状态为 `away` 时无限等待用户输入

**注意**：
- 权限请求会由系统自动处理，AI 无需干预
- 遇到权限暂停时，只需等待系统自动恢复
