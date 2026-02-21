# Remove Whitelist Mechanism Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Remove project-level whitelist mechanism and implement dangerous command warning markers in permission emails.

**Architecture:** Delete whitelist.py, create danger.py for dangerous pattern detection, modify permission_request.py to skip whitelist checks and add danger markers to email subjects.

**Tech Stack:** Python, pytest, IMAP/SMTP email

---

## Prerequisites

Read the design document first:
- `docs/plans/2026-02-21-remove-whitelist-design.md`

---

## Task 1: Create danger.py module

**Files:**
- Create: `src/claude_remote_control/danger.py`
- Test: `tests/test_danger.py`

**Step 1: Write the failing test for danger module**

Create `tests/test_danger.py`:

```python
import pytest
from claude_remote_control.danger import DANGEROUS_COMMANDS, is_dangerous_command


def test_dangerous_commands_list_not_empty():
    """Ensure dangerous commands list is defined."""
    assert len(DANGEROUS_COMMANDS) > 0


def test_is_dangerous_command_empty_string():
    """Empty command should return False."""
    assert is_dangerous_command("") is False


def test_is_dangerous_command_none():
    """None should return False."""
    assert is_dangerous_command(None) is False


def test_is_dangerous_command_non_string():
    """Non-string input should return False."""
    assert is_dangerous_command(123) is False
    assert is_dangerous_command([]) is False


def test_is_dangerous_command_rm_rf_root():
    """rm -rf / should be detected as dangerous."""
    assert is_dangerous_command("rm -rf /") is True


def test_is_dangerous_command_rm_rf_home():
    """rm -rf ~ should be detected as dangerous."""
    assert is_dangerous_command("rm -rf ~") is True


def test_is_dangerous_command_dev_null():
    """Commands redirecting to /dev/ should be dangerous."""
    assert is_dangerous_command("echo test > /dev/null") is True


def test_is_dangerous_command_mkfs():
    """mkfs commands should be dangerous."""
    assert is_dangerous_command("mkfs.ext4 /dev/sda1") is True


def test_is_dangerous_command_dd():
    """dd commands should be dangerous."""
    assert is_dangerous_command("dd if=/dev/zero of=/dev/sda") is True


def test_is_dangerous_command_safe_command():
    """Safe commands should return False."""
    assert is_dangerous_command("git status") is False
    assert is_dangerous_command("ls -la") is False
    assert is_dangerous_command("echo hello") is False


def test_is_dangerous_command_safe_git():
    """Git commands should be safe."""
    assert is_dangerous_command("git add .") is False
    assert is_dangerous_command("git commit -m 'test'") is False
    assert is_dangerous_command("git push") is False


def test_is_dangerous_command_partial_match():
    """Dangerous patterns should match substrings."""
    assert is_dangerous_command("sudo rm -rf /some/path") is True
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/test_danger.py -v
```

Expected: FAIL with "No module named 'claude_remote_control.danger'"

**Step 3: Write minimal implementation**

Create `src/claude_remote_control/danger.py`:

```python
import re
import logging

logger = logging.getLogger(__name__)

# Dangerous command patterns (regex)
DANGEROUS_COMMANDS = [
    r'rm\s+-rf\s+/',
    r'rm\s+-rf\s+~',
    r'>\s*/dev/',
    r'mkfs',
    r'dd\s+if=',
]


def is_dangerous_command(command: str) -> bool:
    """Check if a command is dangerous.

    Args:
        command: The command string to check

    Returns:
        True if command matches a dangerous pattern, False otherwise
    """
    if not command or not isinstance(command, str):
        return False

    for pattern in DANGEROUS_COMMANDS:
        try:
            if re.search(pattern, command):
                return True
        except re.error as e:
            logger.warning(f"Invalid regex pattern: {pattern}, error: {e}")

    return False
```

**Step 4: Run test to verify it passes**

```bash
pytest tests/test_danger.py -v
```

Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/danger.py tests/test_danger.py
git commit -m "feat: add danger.py module with dangerous command detection"
```

---

## Task 2: Update permission_request.py - Remove whitelist import and logic

**Files:**
- Modify: `src/claude_remote_control/hooks/permission_request.py`

**Step 1: Remove whitelist import**

In `src/claude_remote_control/hooks/permission_request.py`, remove line 29:
```python
from claude_remote_control.whitelist import is_whitelisted
```

**Step 2: Add danger import**

Add this import after line 28:
```python
from claude_remote_control.danger import is_dangerous_command
```

**Step 3: Remove whitelist check logic**

Remove lines 203-221 (the entire whitelist check block):
```python
# Check whitelist first
logger.info("Checking whitelist...")
if is_whitelisted(tool, args):
    logger.info(f"Tool '{tool}' is whitelisted, auto-approving")
    # Correct output format for PermissionRequest hook
    # Reference: https://code.claude.com/docs/en/hooks
    decision = {
        "hookSpecificOutput": {
            "hookEventName": "PermissionRequest",
            "decision": {
                "behavior": "allow"
            }
        }
    }
    output = (json.dumps(decision) + "\n").encode('utf-8')
    os.write(1, output)
    sys.exit(0)
else:
    logger.info(f"Tool '{tool}' is NOT whitelisted")
```

**Step 4: Commit**

```bash
git add src/claude_remote_control/hooks/permission_request.py
git commit -m "refactor: remove whitelist import and check logic from permission_request hook"
```

---

## Task 3: Add dangerous command detection to permission_request.py

**Files:**
- Modify: `src/claude_remote_control/hooks/permission_request.py`

**Step 1: Add danger detection after config loading**

After line 236 (after `logger.info(f"Configuration loaded: ...")`), add:

```python
    logger.info("Initializing state manager...")
    state_manager = StateManager(Path.home() / ".claude-remote-control")

    # Check if this is a dangerous command
    is_dangerous = False
    if tool == "Bash":
        command = args.get("command", "")
        is_dangerous = is_dangerous_command(command)
        logger.info(f"Command dangerous check: {is_dangerous}")
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/hooks/permission_request.py
git commit -m "feat: add dangerous command detection to permission_request hook"
```

---

## Task 4: Update email subject to include danger warning

**Files:**
- Modify: `src/claude_remote_control/hooks/permission_request.py`

**Step 1: Modify _send_single_email function signature**

Change the function signature at line 389 to accept `is_dangerous` parameter:

Before:
```python
def _send_single_email(request, config, tmux_session, screen_content, tool, args, state_manager):
```

After:
```python
def _send_single_email(request, config, tmux_session, screen_content, tool, args, state_manager, is_dangerous=False):
```

**Step 2: Update email subject line**

Around line 439, modify the subject line to include danger warning:

Before:
```python
    subject = f"🔒 [CRC] [{machine_name}] [tmux: {tmux_session}] Permission Request #{request.id}"
```

After:
```python
    if is_dangerous:
        subject = f"🔒 [CRC] [{machine_name}] [tmux: {tmux_session}] Permission Request #{request.id} Note: ⚠️ High Risk"
    else:
        subject = f"🔒 [CRC] [{machine_name}] [tmux: {tmux_session}] Permission Request #{request.id}"
```

**Step 3: Update function call to pass is_dangerous**

Find the call to `_send_single_email` around line 342 and update it:

Before:
```python
_send_single_email(request, config, tmux_session, screen_content, tool, args, state_manager)
```

After:
```python
_send_single_email(request, config, tmux_session, screen_content, tool, args, state_manager, is_dangerous)
```

Also find the fallback call around line 368 and update it:

Before:
```python
_send_single_email(request, config, tmux_session, screen_content, tool, args, state_manager)
```

After:
```python
_send_single_email(request, config, tmux_session, screen_content, tool, args, state_manager, is_dangerous)
```

**Step 4: Commit**

```bash
git add src/claude_remote_control/hooks/permission_request.py
git commit -m "feat: add danger warning marker to email subject for dangerous commands"
```

---

## Task 5: Update batch_sender.py for dangerous commands

**Files:**
- Read: `src/claude_remote_control/batch_sender.py`
- Modify: `src/claude_remote_control/batch_sender.py`

**Step 1: Read batch_sender.py to understand structure**

```bash
cat src/claude_remote_control/batch_sender.py
```

**Step 2: Add danger import**

After the existing imports, add:
```python
from claude_remote_control.danger import is_dangerous_command
```

**Step 3: Find where email subject is built for batch emails**

Look for the email subject construction in the batch email sending section.

**Step 4: Update batch email subject to include danger warning**

If any of the batched requests are dangerous, add the warning to the subject.

**Step 5: Commit**

```bash
git add src/claude_remote_control/batch_sender.py
git commit -m "feat: add danger warning marker to batch email subject"
```

---

## Task 6: Remove whitelist.py file

**Files:**
- Delete: `src/claude_remote_control/whitelist.py`

**Step 1: Delete whitelist.py**

```bash
rm src/claude_remote_control/whitelist.py
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/whitelist.py
git commit -m "refactor: remove whitelist.py module"
```

---

## Task 7: Remove whitelist tests

**Files:**
- Read: `tests/test_whitelist.py`
- Delete: `tests/test_whitelist.py`

**Step 1: Read whitelist tests to understand what's being removed**

```bash
cat tests/test_whitelist.py
```

**Step 2: Delete whitelist tests**

```bash
rm tests/test_whitelist.py
```

**Step 3: Commit**

```bash
git add tests/test_whitelist.py
git commit -m "refactor: remove whitelist tests"
```
```

---

## Task 8: Update integration tests

**Files:**
- Read: `tests/test_integration.py`
- Modify: `tests/test_integration.py`

**Step 1: Read integration tests**

```bash
cat tests/test_integration.py
```

**Step 2: Remove any whitelist-related tests**

Look for tests that reference `whitelist`, `is_whitelisted`, `add_to_whitelist` and remove them.

**Step 3: Add tests for dangerous command warning**

Add a test to verify dangerous commands get the warning marker in email subject.

**Step 4: Commit**

```bash
git add tests/test_integration.py
git commit -m "refactor: update integration tests - remove whitelist, add danger tests"
```

---

## Task 9: Create migration guide

**Files:**
- Create: `docs/migration-to-v0.4.0.md`

**Step 1: Write migration guide**

```markdown
# Migration Guide to v0.4.0

## What Changed?

v0.4.0 removes the project-level whitelist mechanism and aligns with Claude Code's native `autoApproveTools` configuration.

## Breaking Changes

- `whitelist.py` and `user_whitelist.json` are no longer used
- Tools that were previously auto-approved by the whitelist now require configuration in Claude Code settings

## Migration Steps

### 1. Delete old whitelist file

```bash
rm ~/.claude-remote-control/user_whitelist.json
```

### 2. Configure Claude Code native autoApproveTools

Edit `~/.claude/settings.json`:

```json
{
  "autoApproveTools": [
    "Read",
    "Glob",
    "Grep"
  ]
}
```

### 3. Test the configuration

Run a command that uses an auto-approved tool (e.g., `Read` tool) to verify it works without prompting.

## Dangerous Commands

Dangerous commands (rm -rf /, mkfs, dd, etc.) are now detected and marked with a warning in permission request emails:

```
🔒 [CRC] [machine] [tmux: session] Permission Request #xxx Note: ⚠️ High Risk
```

These commands still go through the normal approval process - the warning is just for your awareness.

## Need Help?

If you encounter issues, please refer to:
- Design document: `docs/plans/2026-02-21-remove-whitelist-design.md`
- Open an issue on GitHub
```

**Step 2: Commit**

```bash
git add docs/migration-to-v0.4.0.md
git commit -m "docs: add migration guide to v0.4.0"
```

---

## Task 10: Update CHANGELOG

**Files:**
- Modify: `CHANGELOG.md`

**Step 1: Add v0.4.0 entry to CHANGELOG**

Add this entry at the top of CHANGELOG.md:

```markdown
## [0.4.0] - 2026-02-21

### Breaking Changes
- Removed project-level whitelist mechanism (`whitelist.py`)
- Users must now use Claude Code's native `autoApproveTools` configuration
- Deleted `~/.claude-remote-control/user_whitelist.json` support

### Added
- Dangerous command detection module (`danger.py`)
- Warning marker (⚠️) in permission request emails for dangerous commands
- Migration guide for upgrading to v0.4.0

### Changed
- Permission request flow simplified - no longer checks whitelist
- Email subjects for dangerous commands include "Note: ⚠️ High Risk"

### Removed
- `WHITELISTED_TOOLS` - use Claude Code `autoApproveTools` instead
- `WHITELISTED_COMMANDS` - configure in Claude Code settings
- `is_whitelisted()` function
- Whitelist tests
```

**Step 2: Commit**

```bash
git add CHANGELOG.md
git commit -m "docs: add v0.4.0 changelog entry"
```

---

## Task 11: Update README.md

**Files:**
- Read: `README.md`
- Modify: `README.md`

**Step 1: Read current README**

```bash
cat README.md
```

**Step 2: Remove whitelist-related documentation**

Remove any sections that mention:
- `whitelist.py`
- `user_whitelist.json`
- Auto-approved tools in the project whitelist

**Step 3: Add documentation for dangerous command detection**

Add a section explaining dangerous command detection and the warning marker.

**Step 4: Add reference to Claude Code autoApproveTools**

Add instructions on how to configure Claude Code's native `autoApproveTools`.

**Step 5: Commit**

```bash
git add README.md
git commit -m "docs: update README - remove whitelist, add danger detection docs"
```

---

## Task 12: Update DEVELOPMENT.md

**Files:**
- Read: `DEVELOPMENT.md`
- Modify: `DEVELOPMENT.md`

**Step 1: Read current DEVELOPMENT.md**

```bash
cat DEVELOPMENT.md
```

**Step 2: Remove whitelist-related documentation**

Remove sections about whitelist configuration and testing.

**Step 3: Update developer documentation**

Add information about:
- `danger.py` module
- How dangerous command detection works
- How to test dangerous command detection

**Step 4: Commit**

```bash
git add DEVELOPMENT.md
git commit -m "docs: update DEVELOPMENT.md for whitelist removal"
```

---

## Task 13: Run full test suite

**Files:**
- Test: All tests

**Step 1: Run all tests**

```bash
pytest tests/ -v
```

Expected: All tests pass

**Step 2: Run integration tests**

```bash
pytest tests/test_integration.py -v
```

Expected: All tests pass

**Step 3: If tests fail, fix issues and re-run**

```bash
# Fix any failing tests...

# Re-run tests
pytest tests/ -v
```

**Step 4: Commit any test fixes**

```bash
git add .
git commit -m "test: fix test issues after whitelist removal"
```

---

## Task 14: Manual verification

**Files:**
- Manual testing

**Step 1: Test dangerous command detection**

Trigger a dangerous command (e.g., `rm -rf /test`) and verify:
- Email is sent with "Note: ⚠️ High Risk" in subject
- The command still goes through approval process

**Step 2: Test normal command**

Trigger a normal command (e.g., `git status`) and verify:
- Email is sent without warning marker
- Command goes through approval process

**Step 3: Verify old whitelist is ignored**

Verify that tools previously in whitelist (Read, Glob, Grep, Task) are NOT auto-approved unless configured in `~/.claude/settings.json`.

**Step 4: Document any issues**

If issues found, create tasks to address them.

**Step 5: Commit any fixes**

```bash
git add .
git commit -m "fix: address issues from manual verification"
```

---

## Task 15: Final cleanup

**Files:**
- Cleanup

**Step 1: Check for any remaining whitelist references**

```bash
grep -r "whitelist" src/ tests/ --include="*.py"
```

**Step 2: Remove any remaining whitelist references**

If any found, remove or update them appropriately.

**Step 3: Check for any remaining whitelist imports**

```bash
grep -r "from.*whitelist" src/ tests/ --include="*.py"
```

**Step 4: Remove any remaining whitelist imports**

If any found, remove them.

**Step 5: Commit cleanup changes**

```bash
git add .
git commit -m "refactor: final cleanup - remove remaining whitelist references"
```

---

## Task 16: Create release notes

**Files:**
- Create: `RELEASE_NOTES_v0.4.0.md`

**Step 1: Write release notes**

```markdown
# Release Notes v0.4.0

## Summary

v0.4.0 removes the project-level whitelist mechanism and aligns with Claude Code's native permission configuration. This release also introduces dangerous command detection with visual warnings in permission request emails.

## Breaking Changes

### Whitelist Mechanism Removed

The `whitelist.py` module and `user_whitelist.json` file are no longer used. If you previously relied on the project whitelist for auto-approving tools, you must now configure Claude Code's native `autoApproveTools` setting.

### Migration Required

1. Delete the old whitelist file:
   ```bash
   rm ~/.claude-remote-control/user_whitelist.json
   ```

2. Configure Claude Code settings:
   ```json
   // ~/.claude/settings.json
   {
     "autoApproveTools": ["Read", "Glob", "Grep"]
   }
   ```

## New Features

### Dangerous Command Detection

Dangerous commands are now detected and marked with a warning marker (⚠️) in permission request emails:

```
🔒 [CRC] [machine] [tmux: session] Permission Request #xxx Note: ⚠️ High Risk
```

This helps you identify potentially risky operations at a glance.

### Detected Dangerous Patterns

- `rm -rf /` and `rm -rf ~`
- Commands redirecting to `/dev/`
- `mkfs` (filesystem formatting)
- `dd if=` (disk writing)

## Technical Changes

- Added `danger.py` module for dangerous command detection
- Removed `whitelist.py` module
- Simplified permission request hook flow
- Updated email subject generation to include danger warnings

## Documentation

- Added migration guide: `docs/migration-to-v0.4.0.md`
- Updated CHANGELOG.md
- Updated README.md and DEVELOPMENT.md

## Questions?

See the migration guide or open an issue on GitHub.
```

**Step 2: Commit**

```bash
git add RELEASE_NOTES_v0.4.0.md
git commit -m "docs: add v0.4.0 release notes"
```

---

## Post-Implementation Checklist

- [ ] All tests pass
- [ ] Manual verification complete
- [ ] Documentation updated
- [ ] Migration guide created
- [ ] CHANGELOG updated
- [ ] Release notes created
- [ ] No remaining whitelist references in code
- [ ] Git history is clean with descriptive commits
