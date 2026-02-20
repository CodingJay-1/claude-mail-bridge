# Bug: Critical - Custom Command Injection Loop

**Date**: 2026-02-13
**Severity**: CRITICAL
**Status**: Fixed

## Problem

The daemon injected email content into the terminal as custom commands, causing a **runaway loop**:

1. Daemon sends permission request email
2. Daemon fetches its own sent email (UNSEEN)
3. Email content is parsed as `custom` command
4. Custom command is injected into terminal
5. Injection triggers new permission request
6. New email is sent
7. Loop repeats infinitely

## Impact

- User's terminal was flooded with injected commands
- Each injection triggered new permission requests
- System became unusable
- Potential security risk: arbitrary command injection

## Evidence

Log showed:
```
2026-02-13 22:43:58 - Received command: custom with arg: [Claude Code 权限请求] #perm_1a5b1ddd
2026-02-13 22:43:58 - Injected command: [Claude Code 权限请求] #perm_1a5b1ddd
```

Email #232, #233 were **system-sent emails** (not user replies) but were fetched and processed:
```
UNSEEN 邮件 #232
Body: '[Claude Code 权限请求] #perm_1a5b1ddd...'
```

## Root Cause

1. **IMAP UNSEEN search fetches ALL unread emails**, including:
   - User's replies (correct)
   - System's sent emails that are also UNSEEN (incorrect)

2. **Email without In-Reply-To header** should be ignored (they are not replies)

3. **`_handle_custom_command` is dangerous** - it injects arbitrary content into terminal

## Fix Applied

### 1. In-Reply-To Validation
Only process emails that have `In-Reply-To` header AND the header matches one of our sent emails:

```python
def _is_our_email(self, message_id: str) -> bool:
    """Check if a message ID belongs to one of our sent emails."""
    # Check against all known email_thread_ids in sessions and requests
    ...
```

### 2. Message ID Deduplication
Track processed message IDs to prevent re-processing:

```python
self._processed_message_ids: Set[str] = self._load_processed_ids()

# Skip if already processed
if message_id and message_id in self._processed_message_ids:
    return
```

### 3. Disable Custom Command Injection
Disabled the dangerous `_handle_custom_command`:

```python
def _handle_custom_command(self, command: str):
    """Handle unrecognized command - DISABLED for safety."""
    logger.warning(f"Ignoring unrecognized command (custom injection disabled)")
```

## Related Bugs

- Bug #002: QQ Mail quote separator not recognized (also contributed to parsing errors)
