# Email Format Refactor Design

Date: 2026-02-20
Status: Approved

## Overview

Refactor `ask_user_and_wait` and `ask_teammates` MCP tools to enforce strict email format with unified parameter structure.

## Problems

1. `ask_user_and_wait` email format was not enforced - AI could skip background context
2. Two tools (`ask_user_and_wait` vs `ask_teammates`) had unclear usage distinction
3. `ask_user_and_wait` did not support custom title parameter
4. Emoji usage rules were inconsistent

## Solution

### Parameter Structure

**ask_user_and_wait:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `title` | str | Yes | Short summary for email subject |
| `background` | str | Yes | Context and progress status |
| `content` | str | Yes | The question or conclusion message |
| `type` | str | Yes | Must be `"question"` or `"conclusion"` |
| `timeout_minutes` | int | No | Maximum wait time (default: 120) |

**ask_teammates:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `to` | str | Yes | Teammate's email or alias |
| `title` | str | Yes | Short summary for email subject |
| `background` | str | Yes | Context and progress status |
| `content` | str | Yes | The question or conclusion message |
| `type` | str | Yes | Must be `"question"` or `"conclusion"` |

### Email Format

**Subject Format:**

```
ask_user_and_wait:
🎫 [CRC] [machine] [tmux: session] ❓Question #ticket_abc123# (title)
🎫 [CRC] [machine] [tmux: session] 🏁Conclusion #ticket_abc123# (title)

ask_teammates:
🙏 [CRC Teammates] [machine] [tmux: session] ❓Question #ticket_abc123# (title)
🙏 [CRC Teammates] [machine] [tmux: session] 🏁Conclusion #ticket_abc123# (title)
```

**Body Format (system auto-generated):**

```
📝 Background
{background content}

❓ Question / 🏁 Conclusion
{content}

---
{footer}
```

**Footer:**
- Question type: `Please reply directly to this email. Your response will be automatically forwarded to Claude.`
- Conclusion type: `This is a notification email. Reply is not necessary, but your response will be automatically forwarded to Claude.`

### Format Rules

- Emoji prefixes (🎫, 🙏, 📝, ❓, 🏁) are auto-added by system
- AI-provided `background` and `content` are encouraged to use emoji and structured format, but not enforced
- Both tools generate ticket_id for traceability

### Tool Usage Distinction

**ask_user_and_wait:**
- Communicate with the user
- Use when: encountering ambiguity, completing milestones, receiving `[Remote System : Wakeup]` message

**ask_teammates:**
- Communicate with teammates
- Use when: user explicitly specifies teammate's email/alias and message content

## Implementation

### Files to Modify

| File | Changes |
|------|---------|
| `assets/mcps/email_system/mcp.py` | Refactor parameters, update `_EmailFormatter` |
| `assets/skills/claude-remote-control-init/SKILL.md` | Update tool usage documentation |
| `assets/skills/claude-remote-control-wakeup/SKILL.md` | Update email format examples |
| `tests/test_email_service.py` | Update test cases for new parameters |
| `tests/test_email_parser.py` | Verify reply mechanism still works |

### Code Changes

**_EmailFormatter class:**

```python
@dataclass
class _EmailFormatter:
    machine_name: str
    tmux_session: str

    def format_subject(self, ticket_id: str, title: str, type: str, is_teammate: bool = False) -> str:
        emoji = "🙏" if is_teammate else "🎫"
        prefix = "[CRC Teammates]" if is_teammate else "[CRC]"
        type_emoji = "❓" if type == "question" else "🏁"
        type_label = "Question" if type == "question" else "Conclusion"
        return f"{emoji} {prefix} [{self.machine_name}] [tmux: {self.tmux_session}] {type_emoji}{type_label} #{ticket_id}# ({title})"

    def format_body(self, background: str, content: str, type: str) -> str:
        type_emoji = "❓" if type == "question" else "🏁"
        type_label = "Question" if type == "question" else "Conclusion"

        footer = (
            "Please reply directly to this email. Your response will be automatically forwarded to Claude."
            if type == "question"
            else "This is a notification email. Reply is not necessary, but your response will be automatically forwarded to Claude."
        )

        return f"""📝 Background
{background}

{type_emoji} {type_label}
{content}

---
{footer}"""
```

**ask_user_and_wait function:**

```python
@mcp.tool
async def ask_user_and_wait(
    title: str,
    background: str,
    content: str,
    type: str,
    timeout_minutes: int = 120
) -> str:
    """Send email to ask user and wait for reply.

    Args:
        title: Short summary for email subject
        background: Context and progress status
        content: The question or conclusion message
        type: Must be "question" or "conclusion"
        timeout_minutes: Maximum wait time in minutes

    Returns:
        User's reply content

    Raises:
        ValueError: If type is not "question" or "conclusion"
        RuntimeError: Not in tmux environment or not configured
        TimeoutError: No reply received within timeout
    """
    if type not in ("question", "conclusion"):
        raise ValueError('type must be "question" or "conclusion"')
    # ... implementation
```

**ask_teammates function:**

```python
@mcp.tool
async def ask_teammates(
    to: str,
    title: str,
    background: str,
    content: str,
    type: str,
) -> str:
    """Send email to team member (non-blocking).

    Args:
        to: Team member's email or alias
        title: Short summary for email subject
        background: Context and progress status
        content: The question or conclusion message
        type: Must be "question" or "conclusion"

    Returns:
        Send result

    Raises:
        ValueError: If type is invalid or email/alias not in teammates list
        RuntimeError: Not in tmux or not configured
    """
    if type not in ("question", "conclusion"):
        raise ValueError('type must be "question" or "conclusion"')
    # ... implementation
```

### Breaking Changes

This is a **breaking change**:
- Old: `ask_user_and_wait(question="...", context="...")`
- New: `ask_user_and_wait(title="...", background="...", content="...", type="question")`

No backward compatibility needed since this is an internal tool.

### Test Cases

1. **ask_user_and_wait with type="question"**
   - Verify subject format
   - Verify body has `📝 Background` and `❓ Question`
   - Verify footer asks for reply

2. **ask_user_and_wait with type="conclusion"**
   - Verify subject format
   - Verify body has `📝 Background` and `🏁 Conclusion`
   - Verify footer says "Reply is not necessary"

3. **ask_teammates**
   - Verify subject format with 🙏
   - Verify non-blocking behavior
   - Verify ticket_id in subject

4. **Reply mechanism**
   - Verify ticket_id matching still works with new subject format

5. **Error handling**
   - Verify `ValueError` for invalid `type` parameter
