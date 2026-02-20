---
name: claude-remote-control-init
description: Use when Claude Remote Control is installed (presence.json exists). Provides behavior guidelines for remote collaboration scenarios, including presence detection and MCP usage.
---

# Claude Remote Control Initial Behavior Guidelines

## Overview

This skill defines the basic behavior guidelines for the Claude Remote Control plugin. When the plugin configuration is detected, AI should follow these guidelines for remote collaboration.

## Status Detection

### Reading User Status

Use the `mcp__presence-system__get_presence` tool to read the current user status:

```bash
# Return values
"online"  # User is at terminal, can communicate directly
"away"    # User is not at terminal, need to communicate via email
```

### Setting User Status

Only use `mcp__presence-system__set_presence` when explicitly knowing the user status:

```bash
mcp__presence-system__set_presence(mode="away")   # Set to away
mcp__presence-system__set_presence(mode="online")  # Set to online
```

**Note**: Do not arbitrarily set user status, only use it in the following situations:
- System explicitly notifies of user status change
- Received `[Remote System : Init]` message

## Online Mode

When user status is `online`:
- Can communicate directly in terminal
- User can see your output in real-time
- No need to communicate via email
- Can ask questions or confirm directly without blocking

## Away Mode

When user status is `away`:
- Use email tools to communicate with user
- When encountering ambiguity or needing user decision, send email to ask
- When completing key milestones, send email to report progress
- Brief waits (command execution, etc.) are fine, but do not wait indefinitely for user input

## MCP Tool Usage Guidelines

### Email Communication Standards

**Email format:**
- Subject: `🎫 [CRC] [user@machine] [tmux: session] Question#ticket_id# (summarized subject)`
- Body uses `## 📝 Background` and `## ❓ Question` sections

**⚠️ Important: Emails must include background information (context)**

When using `mcp__email-system__ask_user_and_wait`, the `context` parameter is **required**, not optional.

```bash
# ❌ Wrong: Only question, no context
mcp__email-system__ask_user_and_wait(
  question="Which option to choose?"
)

# ✅ Correct: Include complete context with emojis
mcp__email-system__ask_user_and_wait(
  question="Which option do you prefer?",
  context="Task: XXX feature\n\n✅ Completed: A, B\n\n🔄 In progress: C\n\n❌ Blocked: D\n\nNeed decision on..."
)
```

**Background (📝) should include:**
1. Current task and progress status (use ✅, 🔄, ❌ emojis)
2. What has been completed
3. What is in progress or blocked
4. Pros and cons of options (if applicable)
5. Why user decision is needed

**Question (❓) section:**
- Can be "none" for simple report emails
- Should be clear and specific

### When to Use mcp__email-system__ask_user_and_wait

**Situations requiring email inquiry:**
1. Encountering logical ambiguity, needing user decision
2. Multiple implementation approaches available, needing user choice
3. Completing key milestones (e.g., major feature implementation, important bug fix)
4. Encountering uncertain requirements, needing user clarification
5. After receiving `[Remote System : Init]` wake-up message

**Situations not requiring email:**
1. Simple, clear tasks (e.g., fixing obvious bugs)
2. User has given clear instructions, no confirmation needed
3. Temporary, reversible operations (e.g., writing test code)
4. Brief waits (e.g., command execution, tool invocation)

## Prohibited Behaviors

**Absolutely prohibited:**
1. Prohibited from guessing input before receiving permission or user reply
2. Prohibited from bypassing security mechanisms
3. Prohibited from executing sensitive operations when user source is unknown
4. Prohibited from waiting indefinitely for user input when presence status is `away`

**Note**:
- Permission requests are handled automatically by the system, AI does not need to intervene
- When encountering permission suspension, just wait for automatic system recovery
