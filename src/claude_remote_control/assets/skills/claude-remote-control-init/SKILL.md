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
- Received `[Remote System : Wakeup]` message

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

### ⚠️ DO NOT Use AskUserQuestion Tool

The AskUserQuestion tool requires terminal interaction and does not work in remote mode.

**When user is `away`:**
- ❌ DO NOT use `AskUserQuestion` tool
- ❌ Do NOT use interactive prompts that require terminal input
- ✅ Use `mcp__email-system__ask_user_and_wait` instead

**When user is `online`:**
- ✅ AskUserQuestion will work normally
- ✅ Can use interactive prompts directly

**Email Question Format** (when user is away):
```
mcp__email-system__ask_user_and_wait(
    subject="Short summary (50 chars)",
    background="Current context and progress...",
    content="""
**1. Option A: Description...
**2. Option B: Description...
**3. Option C: Description...

Please reply with 1, 2, or 3.
""",
    type="question"
)
```

**Tips:**
- Keep subject under 50 characters
- Include relevant context in background
- Use numbered options (1, 2, 3) for clarity
- Limit to 4 options maximum
- Default timeout is 120 minutes (use `timeout_minutes` to adjust)

## Email MCP Tools

### ask_user_and_wait - Communicate with User

Use this tool to ask questions or report progress to the user.

**Required Parameters:**
- `subject`: Short summary for email subject
- `background`: Context and progress status
- `content`: The question or conclusion message
- `type`: Must be `"question"` or `"conclusion"`

**When to use:**
- Encountering ambiguity needing user decision
- Completing key milestones
- Receiving `[Remote System : Wakeup]` message

**Tip**: If the user explicitly states they just want to send an email as a record/notification and does not need a reply, set `timeout_minutes=0`. The email will be sent immediately without waiting for a response. Only do this when the user's intent is clearly to send a notification, not to ask a question.

### ask_teammates - Communicate with Teammates

Use this tool when user explicitly specifies a teammate's email/alias and message content.

**Required Parameters:**
- `to`: Teammate's email or alias
- `subject`: Short summary for email subject
- `background`: Context and progress status
- `content`: The question or conclusion message
- `type`: Must be `"question"` or `"conclusion"`

**When to use:**
- User explicitly mentions teammate name/email
- User provides specific content to send

### Correct Usage Examples

```bash
# Asking a question to user
ask_user_and_wait(
  subject="Auth method decision",
  background="Task: Implement authentication\n\n✅ Login UI completed\n🔄 Token logic in progress",
  content="Should I use JWT or session-based auth?",
  type="question"
)

# Reporting completion to user
ask_user_and_wait(
  subject="Feature completed",
  background="Task: User authentication\n\n✅ All components done",
  content="Authentication feature is fully implemented and tested.",
  type="conclusion"
)

# Notifying teammate
ask_teammates(
  to="john",
  subject="Code review needed",
  background="PR #123 is ready for review",
  content="Please review the authentication module changes.",
  type="question"
)
```

### Incorrect Usage Examples

```bash
# ❌ Wrong: Missing required parameters
ask_user_and_wait(question="Which option?")

# ❌ Wrong: Using old parameter names
ask_user_and_wait(title="Test", context="...", question="...")

# ❌ Wrong: Using ask_teammates without user specifying teammate
ask_teammates(to="john", question="What do you think?")
```

### Email Format (Auto-Generated by System)

The system automatically generates emails with this format:

**Subject:**
```
🎫 [CRC] [machine] [tmux: session] ❓Question #ticket_xxx# (title)
🎫 [CRC] [machine] [tmux: session] 🏁Conclusion #ticket_xxx# (title)
```

**Body:**
```
📝 Background
{background content}

❓ Question / 🏁 Conclusion
{content}

---
{footer}
```

**Footer:**
- Question: "Please reply directly to this email. Your response will be automatically forwarded to Claude."
- Conclusion: "This is a notification email. Reply is not necessary, but your response will be automatically forwarded to Claude."

**Note:** Emoji prefixes (🎫, 📝, ❓, 🏁) are auto-added by system. AI-provided `background` and `content` are encouraged to use emoji and structured format, but not enforced.

## Prohibited Behaviors

**Absolutely prohibited:**
1. Prohibited from guessing input before receiving permission or user reply
2. Prohibited from bypassing security mechanisms
3. Prohibited from executing sensitive operations when user source is unknown
4. Prohibited from waiting indefinitely for user input when presence status is `away`

**Note**:
- Permission requests are handled automatically by the system, AI does not need to intervene
- When encountering permission suspension, just wait for automatic system recovery
