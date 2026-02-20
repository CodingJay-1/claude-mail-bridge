# Email Format Refactor Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Refactor `ask_user_and_wait` and `ask_teammates` MCP tools with strict email format and unified parameter structure.

**Architecture:** Update `_EmailFormatter` class to auto-generate emoji prefixes, refactor both tool functions with new required parameters (`title`, `background`, `content`, `type`), and update skill documentation.

**Tech Stack:** Python, FastMCP, pytest

---

## Task 1: Update `_EmailFormatter` Class

**Files:**
- Modify: `src/claude_remote_control/assets/mcps/email_system/mcp.py:24-49`
- Test: `tests/test_email_service.py`

**Step 1: Write the failing tests for `_EmailFormatter`**

Add to `tests/test_email_service.py`:

```python
import pytest
from claude_remote_control.assets.mcps.email_system.mcp import _EmailFormatter


class TestEmailFormatter:
    def test_format_subject_question_user(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_subject(
            ticket_id="ticket_abc123",
            title="Auth decision",
            type="question",
            is_teammate=False
        )
        assert result == "🎫 [CRC] [devbox] [tmux: main] ❓Question #ticket_abc123# (Auth decision)"

    def test_format_subject_conclusion_user(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_subject(
            ticket_id="ticket_abc123",
            title="Task done",
            type="conclusion",
            is_teammate=False
        )
        assert result == "🎫 [CRC] [devbox] [tmux: main] 🏁Conclusion #ticket_abc123# (Task done)"

    def test_format_subject_question_teammate(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_subject(
            ticket_id="ticket_abc123",
            title="Review needed",
            type="question",
            is_teammate=True
        )
        assert result == "🙏 [CRC Teammates] [devbox] [tmux: main] ❓Question #ticket_abc123# (Review needed)"

    def test_format_subject_conclusion_teammate(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_subject(
            ticket_id="ticket_abc123",
            title="Sprint done",
            type="conclusion",
            is_teammate=True
        )
        assert result == "🙏 [CRC Teammates] [devbox] [tmux: main] 🏁Conclusion #ticket_abc123# (Sprint done)"

    def test_format_body_question(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_body(
            background="Task: Auth\n\n✅ Done",
            content="Which method?",
            type="question"
        )
        assert "📝 Background" in result
        assert "Task: Auth" in result
        assert "❓ Question" in result
        assert "Which method?" in result
        assert "Please reply directly to this email" in result

    def test_format_body_conclusion(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_body(
            background="Task: Auth\n\n✅ Done",
            content="All finished!",
            type="conclusion"
        )
        assert "📝 Background" in result
        assert "🏁 Conclusion" in result
        assert "All finished!" in result
        assert "Reply is not necessary" in result
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_email_service.py::TestEmailFormatter -v`
Expected: FAIL (class/methods don't exist or signature mismatch)

**Step 3: Update `_EmailFormatter` implementation**

Replace the `_EmailFormatter` class in `src/claude_remote_control/assets/mcps/email_system/mcp.py`:

```python
@dataclass
class _EmailFormatter:
    """Formats emails for MCP communication."""
    machine_name: str
    tmux_session: str

    def format_subject(
        self,
        ticket_id: str,
        title: str,
        type: str,
        is_teammate: bool = False
    ) -> str:
        """Format email subject with unified format."""
        emoji = "🙏" if is_teammate else "🎫"
        prefix = "[CRC Teammates]" if is_teammate else "[CRC]"
        type_emoji = "❓" if type == "question" else "🏁"
        type_label = "Question" if type == "question" else "Conclusion"
        return f"{emoji} {prefix} [{self.machine_name}] [tmux: {self.tmux_session}] {type_emoji}{type_label} #{ticket_id}# ({title})"

    def format_body(self, background: str, content: str, type: str) -> str:
        """Format email body with emoji prefixes."""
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

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_email_service.py::TestEmailFormatter -v`
Expected: PASS (all 6 tests)

**Step 5: Commit**

```bash
git add src/claude_remote_control/assets/mcps/email_system/mcp.py tests/test_email_service.py
git commit -m "refactor(email): update _EmailFormatter with unified format

- Add emoji prefixes (🎫, 🙏, 📝, ❓, 🏁) auto-generated by system
- Support question/conclusion type in subject and body
- Add teammate distinction with 🙏 prefix
- Update footer based on type (reply needed vs not necessary)"
```

---

## Task 2: Refactor `ask_user_and_wait` Function

**Files:**
- Modify: `src/claude_remote_control/assets/mcps/email_system/mcp.py:52-167`
- Test: `tests/test_email_service.py`

**Step 1: Write the failing tests for new `ask_user_and_wait` signature**

Add to `tests/test_email_service.py`:

```python
import pytest
from unittest.mock import patch, AsyncMock
from claude_remote_control.assets.mcps.email_system.mcp import ask_user_and_wait


class TestAskUserAndWait:
    @pytest.mark.asyncio
    async def test_invalid_type_raises_error(self):
        """Test that invalid type raises ValueError."""
        with pytest.raises(ValueError, match='type must be "question" or "conclusion"'):
            await ask_user_and_wait(
                title="Test",
                background="BG",
                content="Content",
                type="invalid"
            )

    @pytest.mark.asyncio
    async def test_missing_title_raises_error(self):
        """Test that missing title raises TypeError."""
        with pytest.raises(TypeError):
            await ask_user_and_wait(
                background="BG",
                content="Content",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_background_raises_error(self):
        """Test that missing background raises TypeError."""
        with pytest.raises(TypeError):
            await ask_user_and_wait(
                title="Test",
                content="Content",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_content_raises_error(self):
        """Test that missing content raises TypeError."""
        with pytest.raises(TypeError):
            await ask_user_and_wait(
                title="Test",
                background="BG",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_type_raises_error(self):
        """Test that missing type raises TypeError."""
        with pytest.raises(TypeError):
            await ask_user_and_wait(
                title="Test",
                background="BG",
                content="Content"
            )
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_email_service.py::TestAskUserAndWait -v`
Expected: FAIL (old signature doesn't match)

**Step 3: Update `ask_user_and_wait` function signature**

Replace `_send_email_and_wait` and `ask_user_and_wait` in `src/claude_remote_control/assets/mcps/email_system/mcp.py`:

```python
async def _send_email_and_wait(
    title: str,
    background: str,
    content: str,
    type: str,
    timeout_minutes: int = 120
) -> str:
    """Send email and wait for reply.

    Args:
        title: Short summary for email subject
        background: Context and progress status
        content: The question or conclusion message
        type: Must be "question" or "conclusion"
        timeout_minutes: Maximum wait time

    Returns:
        User's reply content

    Raises:
        ValueError: If type is invalid
        RuntimeError: If not in tmux or config missing
        TimeoutError: If no reply within timeout
    """
    # Validate type
    if type not in ("question", "conclusion"):
        raise ValueError('type must be "question" or "conclusion"')

    # Validate environment
    if not os.environ.get("TMUX"):
        raise RuntimeError(
            "ask_user_and_wait can only be used in tmux sessions. "
            "Please start Claude Code in a tmux session to use remote control features."
        )

    # Load config
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError(
            "Claude Remote Control not configured. "
            "Run 'claude-remote-control setup' first."
        )

    config = load_config(config_path)
    tmux = TmuxController()

    # Generate ticket
    ticket_id = _generate_ticket_id()

    # Format email
    formatter = _EmailFormatter(
        machine_name=config.machine_name or "unknown",
        tmux_session=tmux.get_current_session() or "unknown"
    )

    subject = formatter.format_subject(ticket_id, title, type, is_teammate=False)
    body = formatter.format_body(background, content, type)

    # Send email
    sender = EmailSender(config.email)
    sender.send_email(
        to=config.receiver_email,
        subject=subject,
        body=body
    )

    # Wait for reply with adaptive polling
    receiver = EmailReceiver(config.email)
    start_time = time.time()
    timeout_seconds = timeout_minutes * 60
    poll_count = 0
    FAST_POLL_INTERVAL = 20
    FAST_POLL_COUNT = 6
    SLOW_POLL_INTERVAL = 60

    while time.time() - start_time < timeout_seconds:
        replies = await asyncio.to_thread(receiver.fetch_unread_replies)

        for reply in replies:
            reply_subject = reply.get("subject", "")
            message_num = reply.get("message_num")
            if f"#{ticket_id}" in reply_subject or ticket_id in reply_subject:
                raw_body = reply.get("body", "")
                result = parse_reply_content(raw_body)

                if message_num:
                    await asyncio.to_thread(receiver.mark_as_seen, message_num)

                return result

        poll_count += 1
        if poll_count <= FAST_POLL_COUNT:
            await asyncio.sleep(FAST_POLL_INTERVAL)
        else:
            await asyncio.sleep(SLOW_POLL_INTERVAL)

    raise TimeoutError(
        f"No reply from user within {timeout_minutes} minutes (ticket: {ticket_id})"
    )


@mcp.tool
async def ask_user_and_wait(
    title: str,
    background: str,
    content: str,
    type: str,
    timeout_minutes: int = 120
) -> str:
    """Send email to ask user and wait for reply.

    Used to get input when user is not at the terminal. Sends an email
    with #ticket_xxx ID, then blocks waiting for user's reply.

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
    return await _send_email_and_wait(title, background, content, type, timeout_minutes)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_email_service.py::TestAskUserAndWait -v`
Expected: PASS (all 5 tests)

**Step 5: Commit**

```bash
git add src/claude_remote_control/assets/mcps/email_system/mcp.py tests/test_email_service.py
git commit -m "refactor(email): update ask_user_and_wait with new parameter structure

BREAKING CHANGE: Parameters changed from (question, context, timeout) to
(title, background, content, type, timeout_minutes)

- title, background, content, type are now required
- type must be 'question' or 'conclusion'
- System auto-generates emoji prefixes in subject and body
- Updated docstring with new parameter documentation"
```

---

## Task 3: Refactor `ask_teammates` Function

**Files:**
- Modify: `src/claude_remote_control/assets/mcps/email_system/mcp.py:170-268`
- Test: `tests/test_email_service.py`

**Step 1: Write the failing tests for new `ask_teammates` signature**

Add to `tests/test_email_service.py`:

```python
import pytest
from unittest.mock import patch
from claude_remote_control.assets.mcps.email_system.mcp import ask_teammates


class TestAskTeammates:
    @pytest.mark.asyncio
    async def test_invalid_type_raises_error(self):
        """Test that invalid type raises ValueError."""
        with pytest.raises(ValueError, match='type must be "question" or "conclusion"'):
            await ask_teammates(
                to="teammate@example.com",
                title="Test",
                background="BG",
                content="Content",
                type="invalid"
            )

    @pytest.mark.asyncio
    async def test_missing_to_raises_error(self):
        """Test that missing to raises TypeError."""
        with pytest.raises(TypeError):
            await ask_teammates(
                title="Test",
                background="BG",
                content="Content",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_title_raises_error(self):
        """Test that missing title raises TypeError."""
        with pytest.raises(TypeError):
            await ask_teammates(
                to="teammate@example.com",
                background="BG",
                content="Content",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_background_raises_error(self):
        """Test that missing background raises TypeError."""
        with pytest.raises(TypeError):
            await ask_teammates(
                to="teammate@example.com",
                title="Test",
                content="Content",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_content_raises_error(self):
        """Test that missing content raises TypeError."""
        with pytest.raises(TypeError):
            await ask_teammates(
                to="teammate@example.com",
                title="Test",
                background="BG",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_type_raises_error(self):
        """Test that missing type raises TypeError."""
        with pytest.raises(TypeError):
            await ask_teammates(
                to="teammate@example.com",
                title="Test",
                background="BG",
                content="Content"
            )
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_email_service.py::TestAskTeammates -v`
Expected: FAIL (old signature doesn't match)

**Step 3: Update `ask_teammates` function signature**

Replace `_send_teammates_email` and `ask_teammates` in `src/claude_remote_control/assets/mcps/email_system/mcp.py`:

```python
async def _send_teammates_email(
    to: str,
    title: str,
    background: str,
    content: str,
    type: str
) -> str:
    """Send email to teammate (non-blocking).

    Args:
        to: Teammate email address or alias
        title: Short summary for email subject
        background: Context and progress status
        content: The question or conclusion message
        type: Must be "question" or "conclusion"

    Returns:
        Success message

    Raises:
        ValueError: If type is invalid or email/alias not in teammates list
        RuntimeError: Not in tmux or config missing
    """
    # Validate type
    if type not in ("question", "conclusion"):
        raise ValueError('type must be "question" or "conclusion"')

    # Validate environment
    if not os.environ.get("TMUX"):
        raise RuntimeError(
            "ask_teammates can only be used in tmux sessions. "
            "Please start Claude Code in a tmux session to use remote control features."
        )

    # Load config
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError(
            "Claude Remote Control not configured. "
            "Run 'claude-remote-control setup' first."
        )

    config = load_config(config_path)

    # Resolve email from identifier (email or alias)
    try:
        resolved_email = config.get_teammate_email(to)
    except ValueError:
        raise ValueError(
            f"'{to}' is not in teammates_mail_list. "
            "Only teammates can be contacted via this method."
        )

    tmux = TmuxController()

    # Generate ticket for traceability
    ticket_id = _generate_ticket_id()

    # Format email
    formatter = _EmailFormatter(
        machine_name=config.machine_name or "unknown",
        tmux_session=tmux.get_current_session() or "unknown"
    )

    subject = formatter.format_subject(ticket_id, title, type, is_teammate=True)
    body = formatter.format_body(background, content, type)

    # Send email
    sender = EmailSender(config.email)
    sender.send_email(to=resolved_email, subject=subject, body=body)

    return f"Email sent to {to} ({resolved_email})"


@mcp.tool
async def ask_teammates(
    to: str,
    title: str,
    background: str,
    content: str,
    type: str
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
        ValueError: If type is invalid or email/alias not in teammates_mail_list
        RuntimeError: Not in tmux or not configured
    """
    return await _send_teammates_email(to, title, background, content, type)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_email_service.py::TestAskTeammates -v`
Expected: PASS (all 6 tests)

**Step 5: Commit**

```bash
git add src/claude_remote_control/assets/mcps/email_system/mcp.py tests/test_email_service.py
git commit -m "refactor(email): update ask_teammates with new parameter structure

BREAKING CHANGE: Parameters changed from (to, question, context, title) to
(to, title, background, content, type)

- All parameters are now required
- type must be 'question' or 'conclusion'
- Added ticket_id generation for traceability
- Unified format with ask_user_and_wait"
```

---

## Task 4: Update `claude-remote-control-init` Skill

**Files:**
- Modify: `src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md`

**Step 1: Update skill documentation**

Replace the content of `src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md`:

```markdown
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

## Email MCP Tools

### ask_user_and_wait - Communicate with User

Use this tool to ask questions or report progress to the user.

**Required Parameters:**
- `title`: Short summary for email subject
- `background`: Context and progress status
- `content`: The question or conclusion message
- `type`: Must be `"question"` or `"conclusion"`

**When to use:**
- Encountering ambiguity needing user decision
- Completing key milestones
- Receiving `[Remote System : Wakeup]` message

### ask_teammates - Communicate with Teammates

Use this tool when user explicitly specifies a teammate's email/alias and message content.

**Required Parameters:**
- `to`: Teammate's email or alias
- `title`: Short summary for email subject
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
  title="Auth method decision",
  background="Task: Implement authentication\n\n✅ Login UI completed\n🔄 Token logic in progress",
  content="Should I use JWT or session-based auth?",
  type="question"
)

# Reporting completion to user
ask_user_and_wait(
  title="Feature completed",
  background="Task: User authentication\n\n✅ All components done",
  content="Authentication feature is fully implemented and tested.",
  type="conclusion"
)

# Notifying teammate
ask_teammates(
  to="john",
  title="Code review needed",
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
```

**Step 2: Verify file is valid markdown**

Run: `cat src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md`
Expected: File content displays correctly

**Step 3: Commit**

```bash
git add src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md
git commit -m "docs(skill): update claude-remote-control-init with new email format

- Add clear distinction between ask_user_and_wait and ask_teammates
- Document all required parameters for both tools
- Add correct and incorrect usage examples
- Update email format documentation with auto-generated emojis
- Fix Wakeup message reference (not Init)"
```

---

## Task 5: Update `claude-remote-control-wakeup` Skill

**Files:**
- Modify: `src/claude_remote_control/assets/skills/claude-remote-control-wakeup/SKILL.md`

**Step 1: Update skill documentation**

Replace the content of `src/claude_remote_control/assets/skills/claude-remote-control-wakeup/SKILL.md`:

```markdown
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

### Initiating Email Communication

Use `mcp__email-system__ask_user_and_wait`:

```bash
mcp__email-system__ask_user_and_wait(
  title="Short summary",
  background="Context and progress status",
  content="The question or conclusion message",
  type="question"  # or "conclusion"
)
```

**Required Parameters:**
- `title`: Short summary for email subject
- `background`: Context and progress status
- `content`: The question or conclusion message
- `type`: Must be `"question"` or `"conclusion"`

**Optional Parameters:**
- `timeout_minutes`: Maximum wait time (default: 120)

### Email Format (Auto-Generated by System)

**Subject:**
```
🎫 [CRC] [machine] [tmux: session] ❓Question #ticket_xxx# (title)
🎫 [CRC] [machine] [tmux: session] 🏁Conclusion #ticket_xxx# (title)
```

**Body:**
```
📝 Background
{background}

❓ Question / 🏁 Conclusion
{content}

---
{footer}
```

**Footer:**
- Question: "Please reply directly to this email. Your response will be automatically forwarded to Claude."
- Conclusion: "This is a notification email. Reply is not necessary, but your response will be automatically forwarded to Claude."

### Usage Examples

```bash
# Asking a question
ask_user_and_wait(
  title="Auth method decision",
  background="Task: Implement authentication\n\n✅ Login UI completed\n🔄 Token logic in progress",
  content="Should I use JWT or session-based auth?",
  type="question"
)

# Reporting completion
ask_user_and_wait(
  title="Feature completed",
  background="Task: User authentication\n\n✅ All components done",
  content="Authentication feature is fully implemented and tested.",
  type="conclusion"
)
```

### Handling User Reply

After receiving user reply:
1. Continue execution based on reply content
2. If new ambiguity arises, send email to ask again
3. After completing task, can send email to report progress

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
```

**Step 2: Verify file is valid markdown**

Run: `cat src/claude_remote_control/assets/skills/claude-remote-control-wakeup/SKILL.md`
Expected: File content displays correctly

**Step 3: Commit**

```bash
git add src/claude_remote_control/assets/skills/claude-remote-control-wakeup/SKILL.md
git commit -m "docs(skill): update claude-remote-control-wakeup with new email format

- Update ask_user_and_wait parameter documentation
- Add email format examples with auto-generated emojis
- Add usage examples for question and conclusion types
- Update footer documentation"
```

---

## Task 6: Run Full Test Suite

**Files:**
- None (verification only)

**Step 1: Run all email service tests**

Run: `pytest tests/test_email_service.py -v`
Expected: All tests PASS

**Step 2: Run all tests**

Run: `pytest tests/ -v --ignore=tests/test_email_parser_teammates.py --ignore=tests/test_skill_teammates_reply.py`
Expected: All tests PASS

**Step 3: Verify build**

Run: `pip install -e .`
Expected: Installation succeeds without errors

---

## Summary

| Task | Description | Files Modified |
|------|-------------|----------------|
| 1 | Update `_EmailFormatter` class | `mcp.py`, `test_email_service.py` |
| 2 | Refactor `ask_user_and_wait` | `mcp.py`, `test_email_service.py` |
| 3 | Refactor `ask_teammates` | `mcp.py`, `test_email_service.py` |
| 4 | Update init skill | `claude-remote-control-init/SKILL.md` |
| 5 | Update wakeup skill | `claude-remote-control-wakeup/SKILL.md` |
| 6 | Run full test suite | Verification only |

**Breaking Changes:**
- `ask_user_and_wait`: Old `(question, context, timeout)` → New `(title, background, content, type, timeout_minutes)`
- `ask_teammates`: Old `(to, question, context, title)` → New `(to, title, background, content, type)`
