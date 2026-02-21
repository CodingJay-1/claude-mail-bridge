# Team Rules for mail_teammates Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add strict privacy controls for `mail_teammates` MCP tool by requiring explicit user approval via a new team_rules skill.

**Architecture:** Add two new required parameters (`_team_rules_skill_invoked`, `_user_check_and_approved`) to the `mail_teammates` tool with runtime validation checks. Create a new skill `claude-remote-control-team_rules` that enforces natural-language confirmation before emailing teammates.

**Tech Stack:** FastMCP, Python 3.x, Markdown

---

### Task 1: Modify mail_teammates tool signature and validation

**Files:**
- Modify: `src/claude_remote_control/assets/mcps/email_system/mcp.py:324-364`

**Step 1: Write the failing test**

```python
# tests/test_mcp_email_system.py
import pytest

@pytest.mark.asyncio
async def test_mail_teammates_requires_team_rules_skill():
    """Test that mail_teammates requires _team_rules_skill_invoked=True"""
    from claude_remote_control.assets.mcps.email_system.mcp import mail_teammates

    with pytest.raises(RuntimeError, match="REQUIRES /claude-remote-control-team_rules"):
        await mail_teammates(
            _init_skill_invoked=True,
            _team_rules_skill_invoked=False,
            _user_check_and_approved=False,
            to="test@example.com",
            subject="Test",
            background="Test background",
            content="Test content",
            type="question"
        )

@pytest.mark.asyncio
async def test_mail_teammates_requires_user_approval():
    """Test that mail_teammates requires _user_check_and_approved=True"""
    from claude_remote_control.assets.mcps.email_system.mcp import mail_teammates

    with pytest.raises(RuntimeError, match="must get explicit user approval"):
        await mail_teammates(
            _init_skill_invoked=True,
            _team_rules_skill_invoked=True,
            _user_check_and_approved=False,
            to="test@example.com",
            subject="Test",
            background="Test background",
            content="Test content",
            type="question"
        )
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_mcp_email_system.py::test_mail_teammates_requires_team_rules_skill -v`
Expected: FAIL with "mail_teammates() got an unexpected keyword argument '_team_rules_skill_invoked'"

**Step 3: Update tool signature and add validation**

```python
# src/claude_remote_control/assets/mcps/email_system/mcp.py

@mcp.tool
async def mail_teammates(
    _init_skill_invoked: bool,
    _team_rules_skill_invoked: bool,
    _user_check_and_approved: bool,
    to: str,
    subject: str,
    background: str,
    content: str,
    type: str
) -> str:
    """Send email to team member (non-blocking).

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-team_rules to be invoked first.
    ⚠️ PRIVACY WARNING: Emailing teammates can leak sensitive information.
    You MUST get EXPLICIT user approval before calling this tool.

    ⚠️ REQUIRED PARAMETERS:
    - _init_skill_invoked: True when init skill was invoked ⚠️ REQUIRED
    - _team_rules_skill_invoked: True when team_rules skill was invoked ⚠️ REQUIRED
    - _user_check_and_approved: True ONLY after getting explicit user approval ⚠️ REQUIRED
    - to: Team member's email or alias ⚠️ REQUIRED
    - subject: Short summary for email subject ⚠️ REQUIRED
    - background: Context and progress status ⚠️ REQUIRED
    - content: The question or conclusion message ⚠️ REQUIRED
    - type: Must be "question" or "conclusion" ⚠️ REQUIRED

    Args:
        _init_skill_invoked: True if /claude-remote-control-init was invoked ⚠️ REQUIRED
        _team_rules_skill_invoked: True if /claude-remote-control-team_rules was invoked ⚠️ REQUIRED
        _user_check_and_approved: True ONLY after getting explicit user approval in natural language ⚠️ REQUIRED
        to: Team member's email or alias ⚠️ REQUIRED
        subject: Short summary for email subject ⚠️ REQUIRED
        background: Context and progress status ⚠️ REQUIRED
        content: The question or conclusion message ⚠️ REQUIRED
        type: Must be "question" or "conclusion" ⚠️ REQUIRED

    Returns:
        Send result

    Raises:
        ValueError: If type is invalid or email/alias not in teammates_mail_list
        RuntimeError: Not in tmux or not configured, or init/team_rules skill not invoked, or user approval not obtained

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init and /claude-remote-control-team_rules to be invoked first.
    ⚠️ ALL 7 parameters (_init_skill_invoked, _team_rules_skill_invoked, _user_check_and_approved, to, subject, background, content, type) are REQUIRED in every call."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-init to be invoked first.")
    if not _team_rules_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-team_rules to be invoked first.")
    if not _user_check_and_approved:
        raise RuntimeError(
            "You must get explicit user approval before emailing teammates. "
            "Confirm with the user in natural language the recipient, subject, and content summary. "
            "Then set _user_check_and_approved=True."
        )
    return await _send_teammates_email(to, subject, background, content, type)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_mcp_email_system.py::test_mail_teammates_requires_team_rules_skill -v`
Expected: PASS

Run: `pytest tests/test_mcp_email_system.py::test_mail_teammates_requires_user_approval -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/assets/mcps/email_system/mcp.py tests/test_mcp_email_system.py
git commit -m "feat: add team_rules_skill_invoked and user_check_and_approved params to mail_teammates

Add strict privacy controls requiring:
- _team_rules_skill_invoked: ensures claude-remote-control-team_rules skill is invoked
- _user_check_and_approved: ensures explicit user approval is obtained

Both parameters are required and validated at runtime with clear error messages.

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 2: Create claude-remote-control-team_rules skill directory

**Files:**
- Create: `src/claude_remote_control/assets/skills/claude-remote-control-team_rules/`

**Step 1: Create directory**

Run: `mkdir -p src/claude_remote_control/assets/skills/claude-remote-control-team_rules`
Expected: Directory created successfully

**Step 2: Commit**

```bash
git add src/claude_remote_control/assets/skills/claude-remote-control-team_rules/
git commit -m "feat: create claude-remote-control-team_rules skill directory

Add directory for new skill that enforces privacy rules for emailing teammates.

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 3: Write claude-remote-control-team_rules SKILL.md

**Files:**
- Create: `src/claude_remote_control/assets/skills/claude-remote-control-team_rules/SKILL.md`

**Step 1: Create the skill markdown file**

```markdown
---
name: claude-remote-control-team_rules
description: Use when operations involve emailing teammates (mail_teammates MCP tool). Defines strict privacy rules for team communication.
---

# Claude Remote Control Team Rules

## Overview

This skill defines strict behavioral guidelines for operations involving emailing teammates. These operations involve privacy risks and require explicit user approval.

## When to Use This Skill

Use when operations involve emailing teammates.

## Core Rule: Explicit Approval Required

**CRITICAL**: Before calling `mail_teammates`, you MUST get explicit user approval.

### Approval Process

1. **Show the draft**: Explain to the user in natural language the recipient, subject, and content summary
2. **Get confirmation**: Wait for user to explicitly approve (e.g., "yes", "send it", "go ahead", "好的", "发送")
3. **Call with approval flag**: Set `_user_check_and_approved=True` when calling the tool

### Example

```
AI: I need to ask Alice about the deployment status.
    Should I send her an email with subject "Deployment status inquiry"?
    Here's what I plan to say: [summary of content]

User: Yes, send it

AI: [calls mail_teammates with _user_check_and_approved=True]
```

## Prohibited Behaviors

**Absolutely prohibited:**
- Do NOT email teammates without getting explicit user approval first
- Do NOT assume approval based on past interactions
- Do NOT send sensitive information without explicit confirmation
- Do NOT call `mail_teammates` without first invoking this skill
```

**Step 2: Verify file exists**

Run: `cat src/claude_remote_control/assets/skills/claude-remote-control-team_rules/SKILL.md | head -5`
Expected: Shows the frontmatter and first few lines of the skill

**Step 3: Commit**

```bash
git add src/claude_remote_control/assets/skills/claude-remote-control-team_rules/SKILL.md
git commit -m "feat: add claude-remote-control-team_rules skill content

Define strict privacy rules for emailing teammates:
- Requires explicit user approval via natural language confirmation
- Clear prohibition behaviors listed
- Example workflow provided for approval process

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 4: Update claude-remote-control-init SKILL.md mail_teammates section

**Files:**
- Modify: `src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md:92-110`

**Step 1: Update the mail_teammates section**

Replace the existing `mail_teammates` section (lines 92-110) with:

```markdown
### mail_teammates - Communicate with Teammates

⚠️ CRITICAL: You MUST invoke /claude-remote-control-team_rules before using this tool.

This tool is for emailing teammates. Due to privacy concerns, strict rules apply.

**When to use:**
- User explicitly mentions teammate name/email
- User provides specific content to send
- After getting explicit user approval through /claude-remote-control-team_rules

**Required parameters include:**
- `_team_rules_skill_invoked`: MUST be True (after invoking team_rules skill)
- `_user_check_and_approved`: MUST be True (only after explicit user approval)

Confirm with the user in natural language before calling this tool.
```

**Step 2: Verify the file was updated**

Run: `grep -A 10 "mail_teammates - Communicate with Teammates" src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md`
Expected: Shows the updated section with team_rules references

**Step 3: Commit**

```bash
git add src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md
git commit -m "docs: update mail_teammates section to require claude-remote-control-team_rules

Update claude-remote-control-init skill to reference the new team_rules skill:
- Add critical warning to invoke team_rules skill first
- Document required parameters for mail_teammates
- Emphasize natural language confirmation requirement

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 5: Install and verify the new skill

**Files:**
- No new files (verification only)

**Step 1: Install the skill**

Run: `python -m claude_remote_control.cli install-claude-plugin`
Expected: Output shows "✓ claude-remote-control-team_rules"

**Step 2: Verify skill installed**

Run: `ls ~/.claude/skills/claude-remote-control-*`
Expected: Shows both claude-remote-control-init and claude-remote-control-team_rules

**Step 3: Verify skill content**

Run: `cat ~/.claude/skills/claude-remote-control-team_rules/SKILL.md | head -10`
Expected: Shows the skill frontmatter and first few lines

**Step 4: Run existing tests to ensure no regression**

Run: `pytest tests/test_mcp_email_system.py -v`
Expected: All tests pass

**Step 5: Final commit (if any test files were updated)**

```bash
# Only if test files were modified
git add tests/
git commit -m "test: update tests for team_rules feature"
```

---

## Summary

After completing all tasks:
- `mail_teammates` tool requires two new parameters with runtime validation
- New `claude-remote-control-team_rules` skill is created and installed
- `claude-remote-control-init` skill updated to reference the new skill
- All tests pass

**Manual testing:**
1. Run `claude-remote-control install-claude-plugin` to install the new skill
2. Open a Claude Code session and mention a teammate to see if the team_rules skill is triggered
3. Verify that `mail_teammates` is not called without explicit user approval
