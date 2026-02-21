# Remove Whitelist Mechanism - Design Document

## Date
2026-02-21

## Overview

Remove the project-level whitelist mechanism and align with Claude Code's native `autoApproveTools` configuration. Keep the dangerous command detection as a warning marker in permission request emails.

## Motivation

- Align with Claude Code ecosystem for better compatibility
- Avoid over-permissive behavior when open-sourcing
- Let users define their own permission boundaries
- Simplify codebase and reduce maintenance overhead

## Architecture

### Current Flow (Before)

```
Request → Hook → Check whitelist?
                  ↓
            ┌─────┴─────┐
            ↓           ↓
          Yes          No
            ↓           ↓
      Auto-approve   Check danger?
                          ↓
                    ┌─────┴─────┐
                    ↓           ↓
                  No          Yes
                    ↓           ↓
              Send email   Deny
```

### New Flow (After)

```
Request → Hook → Check dangerous command? (Bash only)
              ↓
        ┌─────┴─────┐
        ↓           ↓
      No          Yes
        ↓           ↓
  Normal email  Email with warning
  (Request)     (Note: ⚠️ High Risk)
        ↓           ↓
  User approves/rejects ←──┘
```

## Implementation Details

### File Changes

#### Delete
- `src/claude_remote_control/whitelist.py` - Complete removal

#### Modify
- `src/claude_remote_control/hooks/permission_request.py`
  - Remove: `from claude_remote_control.whitelist import is_whitelisted`
  - Remove: Lines 203-221 (whitelist check logic)
  - Add: Import `is_dangerous_command` from danger module
  - Add: Dangerous command detection (only for Bash tool)
  - Add: Email title adjustment based on danger level

#### Create
- `src/claude_remote_control/danger.py` - Dangerous command detection module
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

### Email Subject Format

**Normal Request:**
```
🔒 [CRC] [machine] [tmux: session] Permission Request #xxx
```

**Dangerous Request:**
```
🔒 [CRC] [machine] [tmux: session] Permission Request #xxx Note: ⚠️ High Risk
```

### Hook Logic Flow

```python
def main():
    # Read hook input
    input_data = json.load(sys.stdin)
    tool = input_data.get('tool', '')
    args = input_data.get('args', {})

    # Handle AskUserQuestion interception (unchanged)
    if tool == "AskUserQuestion":
        # ... existing logic ...

    # Check if configured (unchanged)
    if not config_path.exists():
        sys.exit(0)

    # Load config and create request (unchanged)
    config = load_config(config_path)
    # ...

    # Check for dangerous command (NEW)
    is_dangerous = False
    if tool == "Bash":
        command = args.get("command", "")
        is_dangerous = is_dangerous_command(command)

    # Send email with appropriate subject
    subject = build_email_subject(is_dangerous, ...)
    # ...

    # Exit 0 to let terminal/mail approval handle it
    sys.exit(0)
```

## Error Handling

- Regex error in pattern matching: Log warning, treat as not dangerous
- Empty command: Not dangerous
- Non-Bash tools: Skip danger detection
- Non-string command input: Not dangerous

## Testing

### Unit Tests

Create `tests/test_danger.py`:
- Test `is_dangerous_command()` for each pattern
- Test edge cases (empty, None, non-string)
- Test regex error handling

Update `tests/test_permission_request.py`:
- Remove whitelist-related tests
- Add dangerous command email title tests

### Integration Tests

Test scenarios:
- Normal command (git status) → Normal email
- Dangerous command (rm -rf /) → Email with warning marker
- Non-Bash tools (Read, Write) → Normal email
- Not configured → No email, defer to native handling

### Regression Tests

Ensure after removing whitelist:
- AskUserQuestion interception still works
- DND mode still works
- Batch mechanism still works
- Email approval/rejection flow still works

## Migration Guide

For users upgrading from previous versions:

1. **Delete old whitelist file:**
   ```bash
   rm ~/.claude-remote-control/user_whitelist.json
   ```

2. **Configure Claude Code native autoApproveTools:**
   ```json
   // ~/.claude/settings.json
   {
     "autoApproveTools": [
       "Read",
       "Glob",
       "Grep"
     ]
   }
   ```

3. **No action needed for dangerous commands** - they will now show with warning marker in emails.

## Documentation Updates

- `CHANGELOG.md` - Add v0.4.0 entry
- `DEVELOPMENT.md` / `README.md` - Remove whitelist docs, add danger detection docs
- `docs/migration-to-v0.4.0.md` - User migration guide

## Rollback Plan

If issues arise:
1. Keep whitelist.py in git history for reference
2. Document how to restore old behavior
3. Consider adding feature flag for gradual rollout
