# Simplify Teammates to Mail-Only Mode

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Simplify teammates functionality to mail-only mode - AI can only send emails to teammates, never reads their replies. This eliminates all security risks from external emails.

**Architecture:** Remove all reply-processing logic, keep only the ability to send emails. Teammates become notification targets, not conversation partners.

**Tech Stack:** Python, FastMCP, pytest

---

## Overview

**What we keep:**
- `mcp__email_system__ask_teammates` - Send email to teammate (fire and forget)
- `team_system` MCP - Teammates list management (add/remove/list)
- `cli_teammates` commands - CLI for managing teammates list

**What we remove:**
- `ask_teammates_and_wait` - No longer wait for replies
- `check_teammates_mail` - No longer read teammate emails
- `_process_teammates_reply` in daemon - No reply processing
- `teammates_conversation.py` - No conversation state needed
- `teammates-reply` skill - No reply handling
- All reply-related tests

**Security benefit:** No external email can inject commands or influence AI behavior. Teammates are notification targets only.

---

## Task 1: Remove ask_teammates_and_wait and check_teammates_mail from email_system MCP

**Files:**
- Modify: `src/claude_remote_control/assets/mcps/email_system/mcp.py`
- Modify: `src/claude_remote_control/assets/mcps/email_system/__init__.py`
- Test: Update `tests/test_mcp_teammates.py`

**Step 1: Remove ask_teammates_and_wait tool**

Remove the `ask_teammates_and_wait` function from `mcp.py`:

```python
# DELETE THIS ENTIRE FUNCTION:
@mcp.tool
async def ask_teammates_and_wait(
    to: str,
    question: str,
    context: str = None,
    timeout_minutes: int = 120
) -> str:
    ...
```

**Step 2: Remove check_teammates_mail tool**

Remove the `check_teammates_mail` function from `mcp.py`:

```python
# DELETE THIS ENTIRE FUNCTION:
@mcp.tool
async def check_teammates_mail(
    machine_id: str = None,
    session_id: str = None
) -> dict:
    ...
```

**Step 3: Remove helper functions for waiting/reply**

Remove `_send_teammates_email_and_wait` function:

```python
# DELETE THIS ENTIRE FUNCTION:
async def _send_teammates_email_and_wait(...):
    ...
```

**Step 4: Simplify ask_teammates to not return ticket_id**

Modify `ask_teammates` to be simpler (no conversation tracking):

```python
@mcp.tool
async def ask_teammates(
    to: str,
    question: str,
    context: str = None
) -> str:
    """发送邮件给团队成员(非阻塞)。

    Args:
        to: 团队成员邮箱
        question: 要问的问题
        context: 背景信息

    Returns:
        Success message (does not wait for reply)

    Raises:
        RuntimeError: 不在 tmux 中或未配置
        ValueError: 邮箱不在 teammates_mail_list 中
    """
    return _send_teammates_email(to, question, context)
```

**Step 5: Update __init__.py exports**

Remove exports for deleted functions in `__init__.py`:

```python
# Keep only ask_teammates
__all__ = ['ask_teammates']
```

**Step 6: Update tests**

Remove tests for deleted functions in `tests/test_mcp_teammates.py`:
- Delete `test_ask_teammates_and_wait_*` tests
- Delete `test_check_teammates_mail_*` tests
- Keep `test_ask_teammates_*` tests

**Step 7: Run tests**

```bash
pytest tests/test_mcp_teammates.py -v
```

Expected: Only ask_teammates tests remain

**Step 8: Commit**

```bash
git add src/claude_remote_control/assets/mcps/email_system/mcp.py \
        src/claude_remote_control/assets/mcps/email_system/__init__.py \
        tests/test_mcp_teammates.py
git commit -m "refactor: remove teammates reply processing, keep mail-only mode"
```

---

## Task 2: Remove teammates reply processing from daemon

**Files:**
- Modify: `src/claude_remote_control/daemon.py`

**Step 1: Remove _process_teammates_reply method**

Find and remove the entire `_process_teammates_reply` method from `daemon.py`:

```python
# DELETE THIS ENTIRE METHOD:
def _process_teammates_reply(self, reply: dict) -> None:
    ...
```

**Step 2: Remove call to _process_teammates_reply**

Find where `_process_teammates_reply` is called and remove those calls:

```python
# DELETE any lines like:
self._process_teammates_reply(reply)
```

**Step 3: Remove _cleanup_old_teammates_conversations method**

Find and remove the cleanup method:

```python
# DELETE THIS ENTIRE METHOD:
def _cleanup_old_teammates_conversations(self) -> None:
    ...
```

**Step 4: Remove imports related to teammates conversation**

Remove any imports that are no longer needed:

```python
# DELETE if present:
from .teammates_conversation import TeammatesConversation
```

**Step 5: Commit**

```bash
git add src/claude_remote_control/daemon.py
git commit -m "refactor: remove teammates reply processing from daemon"
```

---

## Task 3: Delete teammates_conversation.py

**Files:**
- Delete: `src/claude_remote_control/teammates_conversation.py`
- Modify: `src/claude_remote_control/state.py`
- Delete: `tests/test_teammates_conversation.py`

**Step 1: Delete the file**

```bash
rm src/claude_remote_control/teammates_conversation.py
```

**Step 2: Remove references from state.py**

Remove teammates conversation related methods from `state.py`:

```python
# DELETE these methods if present:
def save_teammates_conversation(...): ...
def load_teammates_conversation(...): ...
```

**Step 3: Delete test file**

```bash
rm tests/test_teammates_conversation.py
```

**Step 4: Delete state teammates test**

```bash
rm tests/test_state_teammates.py
```

**Step 5: Commit**

```bash
git add -A
git commit -m "refactor: delete teammates_conversation module (no longer needed)"
```

---

## Task 4: Delete teammates-reply skill

**Files:**
- Delete: `src/claude_remote_control/assets/skills/claude-remote-control-teammates-reply/`
- Delete: `tests/test_skill_teammates_reply.py`

**Step 1: Delete skill directory**

```bash
rm -rf src/claude_remote_control/assets/skills/claude-remote-control-teammates-reply/
```

**Step 2: Delete skill test**

```bash
rm tests/test_skill_teammates_reply.py
```

**Step 3: Commit**

```bash
git add -A
git commit -m "refactor: delete teammates-reply skill (no longer processing replies)"
```

---

## Task 5: Remove teammates email parsing from email_parser.py

**Files:**
- Modify: `src/claude_remote_control/email_parser.py`
- Test: Update related tests

**Step 1: Remove parse_teammates_subject function**

Find and remove:

```python
# DELETE THIS FUNCTION:
def parse_teammates_subject(subject: str) -> dict:
    ...
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/email_parser.py
git commit -m "refactor: remove teammates subject parsing"
```

---

## Task 6: Delete integration test for teammates replies

**Files:**
- Delete: `tests/test_integration_teammates.py`

**Step 1: Delete the file**

```bash
rm tests/test_integration_teammates.py
```

**Step 2: Commit**

```bash
git add -A
git commit -m "refactor: delete teammates integration test (reply flow no longer exists)"
```

---

## Task 7: Update email_service.py - remove ticket_id from send_teammates_email

**Files:**
- Modify: `src/claude_remote_control/email_service.py`

**Step 1: Simplify send_teammates_email signature**

Remove ticket_id parameter (no longer needed for tracking):

```python
def send_teammates_email(
    self,
    to: str,
    question: str,
    context: Optional[str] = None,
    machine_id: str = "",
    tmux_session: str = ""
) -> str:
    """Send email to teammate.

    Args:
        to: Recipient email
        question: The question/content to send
        context: Background context (optional)
        machine_id: Machine name for subject
        tmux_session: Tmux session name for subject

    Returns:
        Message-ID of sent email
    """
    # Format subject: 🙏 [CRC Teammates] AskForHelp: [machine_id] [tmux: session]
    subject = f"🙏 [CRC Teammates] AskForHelp: [{machine_id}] [tmux: {tmux_session}]"

    # Format body
    parts = []
    if context:
        parts.append("## 背景")
        parts.append(context)
        parts.append("")

    parts.append("## 问题")
    parts.append(question)
    parts.append("")
    parts.append("---")
    parts.append("此邮件为通知性质，无需回复。")

    body = "\n".join(parts)

    # Send email
    return self.send_email(to=to, subject=subject, body=body)
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/email_service.py
git commit -m "refactor: simplify send_teammates_email, remove ticket tracking"
```

---

## Task 8: Delete security tests directory (no longer needed)

**Files:**
- Delete: `tests/security/`

**Step 1: Delete directory**

```bash
rm -rf tests/security/
```

**Step 2: Commit**

```bash
git add -A
git commit -m "refactor: delete security tests (no longer processing external emails)"
```

---

## Task 9: Update MCP __init__.py to export only remaining tools

**Files:**
- Modify: `src/claude_remote_control/assets/mcps/email_system/__init__.py`

**Step 1: Update exports**

```python
"""Email system MCP tools."""
from .mcp import mcp, ask_teammates, ask_user_and_wait, check_teammates_mail

__all__ = ['mcp', 'ask_teammates', 'ask_user_and_wait']
```

Note: `check_teammates_mail` is removed from exports but kept for internal use if needed.

Actually, let's remove it entirely if not used:

```python
"""Email system MCP tools."""
from .mcp import mcp, ask_teammates, ask_user_and_wait

__all__ = ['mcp', 'ask_teammates', 'ask_user_and_wait']
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/assets/mcps/email_system/__init__.py
git commit -m "refactor: update email_system exports for mail-only mode"
```

---

## Task 10: Run full test suite and fix any issues

**Files:**
- None (verification task)

**Step 1: Run all tests**

```bash
pytest tests/ -v --ignore=tests/security
```

**Step 2: Fix any failing tests**

If tests fail due to missing imports or deleted modules, fix them.

**Step 3: Commit any fixes**

```bash
git add -A
git commit -m "fix: resolve test failures after teammates simplification"
```

---

## Task 11: Clean up plan/design documents

**Files:**
- Delete: `docs/plans/2026-02-20-teammates-security-system.md`
- Delete: `docs/designs/2026-02-20-teammates-security-system-design.md`

**Step 1: Delete obsolete documents**

```bash
rm docs/plans/2026-02-20-teammates-security-system.md
rm docs/designs/2026-02-20-teammates-security-system-design.md
```

**Step 2: Commit**

```bash
git add -A
git commit -m "docs: remove obsolete teammates security system documents"
```

---

## Summary

After completing this plan:

### What remains for Teammates:
- `mcp__email_system__ask_teammates` - Send email (fire and forget)
- `mcp__team_system__add_to_teammates` - Add to list
- `mcp__team_system__remove_from_teammates` - Remove from list
- `mcp__team_system__get_teammates_list` - View list
- `claude-remote-control teammates add/remove/list` - CLI commands

### What was removed:
- All reply processing
- All conversation state tracking
- All security detection (no longer needed)
- teammates-reply skill
- Integration tests for reply flow

### Security benefit:
Zero risk from external emails. Teammates can only receive notifications, never influence AI behavior.
