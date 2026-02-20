---
name: claude-remote-control-wakeup
description: Use when AI receives messages starting with `[Remote System : type]`. Provides guidelines for handling system wake-up messages and email communication.
---

# Claude Remote Control Wake-up Response Guidelines

## Overview

This skill defines how to respond to system wake-up messages and conduct email communication. When AI receives system messages starting with `[Remote System : type]`, it must follow these guidelines.

## System Message Recognition

### Message Format

System messages use a unified format: `[Remote System : type]`

**Type definitions:**
- `Wakeup` - Wake-up instruction, user requests communication with AI via email

### Detection Method

When a message starting with `[Remote System :` appears in the terminal, immediately identify it as a system message.

## Wake-up Response Flow

### Standard Flow (Receiving Wakeup Message)

When receiving a `[Remote System : Wakeup]` message:

1. **Immediately stop current operation**
   - Stop any tool calls in progress
   - Do not continue processing current task

2. **Set user status to away**
   ```bash
   mcp__presence-system__set_presence(mode="away")
   ```

3. **Wait for further user instructions**
   - Use `mcp__email-system__ask_user_and_wait` to ask user
   - Or execute specified operations based on message content

### Example

```
[Remote System : Wakeup] User requested mail communication.

--- User's Email ---
Continue processing the previous task

IMPORTANT: The user is NOT at the terminal. Please set user presence to 'away'
and YOU MUST USE ask_user_and_wait for further movement.
```

**Response steps:**
1. Stop current operation
2. `mcp__presence-system__set_presence(mode="away")`
3. Call `mcp__email-system__ask_user_and_wait` to contact user

## Email Communication Flow

### Email Format Standards

**Subject format:**
```
🎫 [CRC] [user@machine] [tmux: session] Question#ticket_id# (summarized subject)
```
- Emoji at the beginning is preferred but optional
- End with a short AI-generated summary of the topic

**Body format:**
```
## 📝 Background

[Context with paragraphs and emojis for easy reading]

## ❓ Question

[The question, or "none" for report-only emails]
```

### Initiating Email Communication

Use `mcp__email-system__ask_user_and_wait`:

```bash
mcp__email-system__ask_user_and_wait(
  question="Question content (or 'none' for reports)",
  context="Background information (required)",
  timeout_minutes=120
)
```

**Parameter description:**
- `question`: The question to ask user. Use "none" for simple report emails.
- `context`: **Required**. Background information that summarizes current task progress and necessary details.
- `timeout_minutes`: Maximum wait time (default 120 minutes)

**⚠️ Email Communication Best Practices:**

**Background (📝) should:**
- Summarize current task progress and completion status
- Include necessary details organized into paragraphs
- Use emojis for easy reading (e.g., ✅ completed, 🔄 in progress, ❌ blocked)
- Be comprehensive so users don't need to recall context

**Question (❓) should:**
- Be clear and specific
- Can be "none" for simple report emails
- Include options with pros/cons if asking for a decision

**Example email:**
```
Subject: 🎫 [CRC] [user@machine] [tmux: main] Question#ticket_abc123# (Auth method decision)

## 📝 Background

Task: Implement user authentication

✅ Completed:
- Login page UI
- API endpoint design

🔄 In progress:
- Token refresh logic

❌ Blocked:
- Need database schema approval

## ❓ Question

Should I use JWT or session-based auth?
- JWT: Stateless, scalable, good for microservices
- Session: Simpler, more secure for monolithic apps
```

### Handling User Reply

After receiving user reply:
1. Continue execution based on reply content
2. If new ambiguity arises, send email to ask again
3. After completing task, can send email to report progress

### Progress Report

After completing key milestones, can proactively send email to report:
```bash
mcp__email-system__ask_user_and_wait(
  question="Task completed, what's next?",
  context="Summary of completed tasks..."
)
```

## Common Scenarios

### Scenario 1: Receiving mail me wake-up

After user replies "mail me", system will send a wake-up message.

**AI Response:**
1. Immediately stop current operation
2. Set presence to away
3. Send email to ask user requirements

### Scenario 2: Encountering ambiguity needing decision

In away mode, encountering situations requiring user decision.

**AI Response:**
1. Send email describing situation and options
2. Wait for user choice
3. Continue execution based on choice

### Scenario 3: Completing key milestone

After completing important task or feature.

**AI Response:**
1. Send email to report completion status
2. Ask for next requirements
3. Wait for user instructions

## Notes

1. **Priority**: System messages have highest priority, handle immediately upon receipt
2. **Do not ignore**: Do not ignore any message starting with `[Remote System :`
3. **Timely response**: Immediately stop current operation after receiving wake-up message
4. **Status synchronization**: Ensure presence status is consistent with actual user status
