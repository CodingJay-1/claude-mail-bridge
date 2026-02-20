# Email Parsing Improvement and Custom Command Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add SEEN flag marking for processed emails and re-enable custom commands with security blacklist checks.

**Architecture:** Create a new `security.py` module with command validation, modify `email_service.py` to mark emails as SEEN after processing, and update `daemon.py` to re-enable custom command handling with security checks.

**Tech Stack:** Python 3.x, imaplib, re (regex)

---

## Task 1: Create Security Module with is_command_safe()

**Files:**
- Create: `src/claude_remote_control/security.py`
- Test: `tests/test_security.py`

**Step 1: Write the failing test**

```python
# tests/test_security.py
"""Tests for security module - command validation."""
import pytest
from claude_remote_control.security import is_command_safe, DANGEROUS_PATTERNS


class TestIsCommandSafe:
    """Test suite for is_command_safe function."""

    def test_safe_command_ls(self):
        """Test that 'ls' command is safe."""
        assert is_command_safe("ls -la") is True

    def test_safe_command_cat(self):
        """Test that 'cat' command is safe."""
        assert is_command_safe("cat file.txt") is True

    def test_safe_command_echo(self):
        """Test that 'echo' command is safe."""
        assert is_command_safe("echo hello") is True

    def test_safe_command_git(self):
        """Test that 'git' commands are safe."""
        assert is_command_safe("git status") is True
        assert is_command_safe("git commit -m 'message'") is True

    def test_dangerous_rm_rf(self):
        """Test that 'rm -rf' is blocked."""
        assert is_command_safe("rm -rf /") is False
        assert is_command_safe("rm -rf home") is False

    def test_dangerous_sudo(self):
        """Test that 'sudo' is blocked."""
        assert is_command_safe("sudo rm file") is False
        assert is_command_safe("sudo apt install") is False

    def test_dangerous_chmod_777(self):
        """Test that 'chmod 777' is blocked."""
        assert is_command_safe("chmod 777 file") is False

    def test_dangerous_dev_null(self):
        """Test that redirect to /dev/null is blocked."""
        assert is_command_safe("cat file > /dev/null") is False

    def test_dangerous_curl_pipe_sh(self):
        """Test that 'curl | sh' is blocked."""
        assert is_command_safe("curl http://example.com | sh") is False
        assert is_command_safe("curl example.com/script.sh | bash") is False

    def test_dangerous_wget_pipe_sh(self):
        """Test that 'wget | sh' is blocked."""
        assert is_command_safe("wget http://example.com | sh") is False

    def test_dangerous_eval(self):
        """Test that 'eval' is blocked."""
        assert is_command_safe("eval('code')") is False
        assert is_command_safe("eval (something)") is False

    def test_dangerous_exec(self):
        """Test that 'exec' is blocked."""
        assert is_command_safe("exec('code')") is False
        assert is_command_safe("exec (command)") is False

    def test_command_length_limit(self):
        """Test that commands over 1000 characters are blocked."""
        long_command = "echo " + "a" * 1000
        assert is_command_safe(long_command) is False

    def test_command_exactly_1000_chars(self):
        """Test that command of exactly 1000 chars is allowed."""
        command = "echo " + "a" * 995  # Total = 1000
        assert is_command_safe(command) is True

    def test_empty_command(self):
        """Test that empty command is safe."""
        assert is_command_safe("") is True

    def test_whitespace_command(self):
        """Test that whitespace-only command is safe."""
        assert is_command_safe("   ") is True


class TestDangerousPatterns:
    """Test that DANGEROUS_PATTERNS contains expected patterns."""

    def test_patterns_exist(self):
        """Verify dangerous patterns are defined."""
        assert len(DANGEROUS_PATTERNS) > 0

    def test_patterns_are_strings(self):
        """Verify all patterns are strings."""
        for pattern in DANGEROUS_PATTERNS:
            assert isinstance(pattern, str)
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_security.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'claude_remote_control.security'"

**Step 3: Write minimal implementation**

```python
# src/claude_remote_control/security.py
"""Security utilities for command validation."""
import re
from typing import List

# Dangerous command patterns (regex)
DANGEROUS_PATTERNS: List[str] = [
    r'rm\s+-rf',           # Recursive force delete
    r'sudo\s+',            # Privilege escalation
    r'chmod\s+777',        # Dangerous permissions
    r'>\s*/dev/null',      # Redirect to null (hiding output)
    r'curl.*\|\s*sh',      # Remote script execution via curl
    r'wget.*\|\s*sh',      # Remote script execution via wget
    r'eval\s*\(',          # Dynamic code execution
    r'exec\s*\(',          # Dynamic code execution
]

# Maximum allowed command length
MAX_COMMAND_LENGTH = 1000


def is_command_safe(command: str) -> bool:
    """Check if a command is safe to execute.

    Args:
        command: The command string to validate.

    Returns:
        True if the command is considered safe, False otherwise.
    """
    # Check command length
    if len(command) > MAX_COMMAND_LENGTH:
        return False

    # Check against dangerous patterns
    for pattern in DANGEROUS_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return False

    return True
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_security.py -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/security.py tests/test_security.py
git commit -m "feat(security): add command validation with dangerous pattern blacklist"
```

---

## Task 2: Add SEEN Flag Marking for Processed Emails

**Files:**
- Modify: `src/claude_remote_control/email_service.py:180-191`
- Modify: `tests/test_email_service.py`

**Step 1: Write the failing test**

```python
# Add to tests/test_email_service.py

class TestEmailReceiverSeenFlag:
    """Tests for SEEN flag marking."""

    def test_mark_email_as_seen_after_parse(self, mock_imap):
        """Test that successfully parsed emails are marked as SEEN."""
        import imaplib
        from unittest.mock import MagicMock, patch
        from claude_remote_control.email_service import EmailReceiver, EmailConfig

        config = EmailConfig(
            smtp_host="smtp.example.com",
            smtp_port=465,
            imap_host="imap.example.com",
            imap_port=993,
            user="test@example.com",
            password="password"
        )

        receiver = EmailReceiver(config)

        # Mock IMAP connection and responses
        mock_imap_instance = MagicMock()
        mock_imap_instance.search.return_value = ('OK', [b'1'])
        mock_imap_instance.fetch.return_value = ('OK', [(b'1', b'From: sender@example.com\nSubject: Test\nIn-Reply-To: <123@test.com>\nMessage-ID: <msg123@test.com>\n\nyes')])
        mock_imap_instance.select.return_value = ('OK', [])
        mock_imap_instance.close.return_value = None
        mock_imap_instance.logout.return_value = None

        with patch.object(imaplib, 'IMAP4_SSL', return_value=mock_imap_instance):
            receiver.fetch_unread_replies()

        # Verify store was called to mark as SEEN
        mock_imap_instance.store.assert_called_once_with(b'1', '+FLAGS', '\\Seen')

    def test_no_seen_flag_on_parse_failure(self, mock_imap):
        """Test that SEEN flag is not set when email parsing fails."""
        import imaplib
        from unittest.mock import MagicMock, patch
        from claude_remote_control.email_service import EmailReceiver, EmailConfig

        config = EmailConfig(
            smtp_host="smtp.example.com",
            smtp_port=465,
            imap_host="imap.example.com",
            imap_port=993,
            user="test@example.com",
            password="password"
        )

        receiver = EmailReceiver(config)

        # Mock IMAP - fetch returns invalid data
        mock_imap_instance = MagicMock()
        mock_imap_instance.search.return_value = ('OK', [b'1'])
        mock_imap_instance.fetch.return_value = ('BAD', [])  # Fetch fails
        mock_imap_instance.select.return_value = ('OK', [])
        mock_imap_instance.close.return_value = None
        mock_imap_instance.logout.return_value = None

        with patch.object(imaplib, 'IMAP4_SSL', return_value=mock_imap_instance):
            receiver.fetch_unread_replies()

        # Verify store was NOT called
        mock_imap_instance.store.assert_not_called()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_email_service.py::TestEmailReceiverSeenFlag -v`
Expected: FAIL - store method not called

**Step 3: Write minimal implementation**

Modify `src/claude_remote_control/email_service.py` - update the `fetch_unread_replies` method:

```python
# In email_service.py, modify the loop in fetch_unread_replies (around line 180-191)
# Change from:

for num in messages[0].split():
    status, data = imap.fetch(num, '(RFC822)')
    if status != 'OK':
        continue

    raw_email = data[0][1]
    msg = email.message_from_bytes(raw_email)

    # Extract relevant info
    reply = self._parse_email(msg)
    if reply:
        replies.append(reply)

# To:

for num in messages[0].split():
    status, data = imap.fetch(num, '(RFC822)')
    if status != 'OK':
        continue

    raw_email = data[0][1]
    msg = email.message_from_bytes(raw_email)

    # Extract relevant info
    reply = self._parse_email(msg)
    if reply:
        replies.append(reply)
        # Mark as SEEN after successful parse
        imap.store(num, '+FLAGS', '\\Seen')
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_email_service.py::TestEmailReceiverSeenFlag -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/email_service.py tests/test_email_service.py
git commit -m "feat(email): mark processed emails as SEEN in IMAP"
```

---

## Task 3: Re-enable Custom Command Handling with Security Check

**Files:**
- Modify: `src/claude_remote_control/daemon.py:436-441`
- Modify: `tests/test_daemon.py`

**Step 1: Write the failing test**

```python
# Add to tests/test_daemon.py

class TestCustomCommandHandling:
    """Tests for custom command handling with security checks."""

    def test_safe_custom_command_executed(self, mock_config, mock_state_path):
        """Test that safe custom commands are executed."""
        from unittest.mock import MagicMock, patch
        from claude_remote_control.daemon import Daemon

        daemon = Daemon(mock_config, mock_state_path)
        daemon.tmux = MagicMock()

        with patch('claude_remote_control.daemon.is_command_safe', return_value=True):
            daemon._handle_custom_command("ls -la", "session_123")

        daemon.tmux.send_keys.assert_called_once_with("session_123", "ls -la")

    def test_dangerous_custom_command_blocked(self, mock_config, mock_state_path):
        """Test that dangerous custom commands are blocked."""
        from unittest.mock import MagicMock, patch
        from claude_remote_control.daemon import Daemon

        daemon = Daemon(mock_config, mock_state_path)
        daemon.tmux = MagicMock()

        with patch('claude_remote_control.daemon.is_command_safe', return_value=False):
            daemon._handle_custom_command("rm -rf /", "session_123")

        # tmux.send_keys should NOT be called
        daemon.tmux.send_keys.assert_not_called()

    def test_dangerous_command_logged(self, mock_config, mock_state_path, caplog):
        """Test that blocked commands are logged as warnings."""
        import logging
        from unittest.mock import MagicMock, patch
        from claude_remote_control.daemon import Daemon

        daemon = Daemon(mock_config, mock_state_path)
        daemon.tmux = MagicMock()

        with caplog.at_level(logging.WARNING):
            with patch('claude_remote_control.daemon.is_command_safe', return_value=False):
                daemon._handle_custom_command("sudo rm -rf /", "session_123")

        assert "Blocked dangerous command" in caplog.text
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_daemon.py::TestCustomCommandHandling -v`
Expected: FAIL - custom commands are currently disabled

**Step 3: Write minimal implementation**

Modify `src/claude_remote_control/daemon.py`:

```python
# At the top of daemon.py, add import (around line 13):
from .security import is_command_safe

# Modify _handle_custom_command method (around line 436-441):
# Change from:

def _handle_custom_command(self, command: str):
    """Handle unrecognized command - DISABLED for safety."""
    # SECURITY: Custom command injection is disabled to prevent accidental
    # execution of arbitrary commands. If this feature is needed, add
    # proper validation and explicit user opt-in.
    logger.warning(f"Ignoring unrecognized command (custom injection disabled): {command[:50]}...")

# To:

def _handle_custom_command(self, command: str, tmux_session: str):
    """Handle custom command with security checks.

    Args:
        command: The command to execute.
        tmux_session: The tmux session ID to send the command to.
    """
    if not is_command_safe(command):
        logger.warning(f"Blocked dangerous command: {command[:50]}...")
        return

    logger.info(f"Executing custom command in session {tmux_session}: {command[:50]}...")
    self.tmux.send_keys(tmux_session, command)
```

**Step 4: Update the caller in _process_reply**

Also need to update the call site in `_process_reply` method (around line 190-191):

```python
# Change from:
elif cmd_type == 'custom':
    self._handle_custom_command(arg)

# To:
elif cmd_type == 'custom':
    # Get tmux session from the matched request
    tmux_session_id = self._get_tmux_session_for_request(matched_request_id)
    if tmux_session_id:
        self._handle_custom_command(arg, tmux_session_id)
    else:
        logger.warning(f"No tmux session found for custom command")
```

And add the helper method:

```python
def _get_tmux_session_for_request(self, request_id: Optional[str]) -> Optional[str]:
    """Get tmux session ID for a request or session.

    Args:
        request_id: The request or session ID.

    Returns:
        The tmux session ID, or None if not found.
    """
    if not request_id:
        return None

    # Try loading as a request first
    request = self.state_manager.load_request(request_id)
    if request:
        tmux_session_id = request.tmux_session_id
        if not tmux_session_id:
            tmux_session_id = request.tmux_session
        return tmux_session_id

    # Try loading as a session
    session = self.state_manager.load_session(request_id)
    if session:
        return session.tmux_session_id or session.tmux_session

    return None
```

**Step 5: Run test to verify it passes**

Run: `pytest tests/test_daemon.py::TestCustomCommandHandling -v`
Expected: All tests PASS

**Step 6: Commit**

```bash
git add src/claude_remote_control/daemon.py tests/test_daemon.py
git commit -m "feat(daemon): re-enable custom commands with security blacklist check"
```

---

## Task 4: Add Integration Test for Custom Commands

**Files:**
- Modify: `tests/test_integration.py`

**Step 1: Write the integration test**

```python
# Add to tests/test_integration.py

class TestCustomCommandIntegration:
    """Integration tests for custom command flow."""

    def test_safe_command_end_to_end(self, tmp_path, mock_email_config):
        """Test that a safe command flows through the entire system."""
        from unittest.mock import MagicMock, patch
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config

        # Create config
        config = Config(
            email=mock_email_config,
            machine_name="test-machine",
            receiver_email="admin@example.com",
            poll_interval=60
        )

        # Create daemon
        daemon = Daemon(config, tmp_path)

        # Mock email receiver to return a custom command reply
        mock_reply = {
            'from': 'admin@example.com',
            'subject': 'Re: [Claude] session_abc123',
            'body': 'git status',
            'in_reply_to': '<session_abc123@example.com>',
            'message_id': '<reply123@example.com>'
        }

        # Create a session file
        session_file = tmp_path / "sessions" / "session_abc123.json"
        session_file.parent.mkdir(parents=True, exist_ok=True)
        session_file.write_text('{"id": "session_abc123", "tmux_session_id": "tmux_123", "email_thread_id": "<session_abc123@example.com>"}')

        # Mock tmux
        daemon.tmux = MagicMock()

        with patch.object(daemon.email_receiver, 'fetch_unread_replies', return_value=[mock_reply]):
            daemon._poll_and_process()

        # Verify command was sent to tmux
        daemon.tmux.send_keys.assert_called_once_with("tmux_123", "git status")

    def test_dangerous_command_blocked_end_to_end(self, tmp_path, mock_email_config):
        """Test that a dangerous command is blocked at the daemon level."""
        from unittest.mock import MagicMock, patch
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config

        config = Config(
            email=mock_email_config,
            machine_name="test-machine",
            receiver_email="admin@example.com",
            poll_interval=60
        )

        daemon = Daemon(config, tmp_path)

        mock_reply = {
            'from': 'admin@example.com',
            'subject': 'Re: [Claude] session_abc123',
            'body': 'rm -rf /',
            'in_reply_to': '<session_abc123@example.com>',
            'message_id': '<reply456@example.com>'
        }

        session_file = tmp_path / "sessions" / "session_abc123.json"
        session_file.parent.mkdir(parents=True, exist_ok=True)
        session_file.write_text('{"id": "session_abc123", "tmux_session_id": "tmux_123", "email_thread_id": "<session_abc123@example.com>"}')

        daemon.tmux = MagicMock()

        with patch.object(daemon.email_receiver, 'fetch_unread_replies', return_value=[mock_reply]):
            daemon._poll_and_process()

        # Verify command was NOT sent to tmux
        daemon.tmux.send_keys.assert_not_called()
```

**Step 2: Run test to verify it passes**

Run: `pytest tests/test_integration.py::TestCustomCommandIntegration -v`
Expected: All tests PASS

**Step 3: Commit**

```bash
git add tests/test_integration.py
git commit -m "test(integration): add end-to-end tests for custom command flow"
```

---

## Task 5: Run Full Test Suite and Verify

**Step 1: Run all tests**

Run: `pytest tests/ -v`
Expected: All tests PASS

**Step 2: Run linting/type checking if configured**

Run: `ruff check src/` (if ruff is configured)
Expected: No errors

**Step 3: Final commit**

```bash
git add -A
git commit -m "feat: complete email parsing improvements and custom command re-enablement"
```

---

## Summary

| Task | Description | Files |
|------|-------------|-------|
| 1 | Create security module | `security.py`, `test_security.py` |
| 2 | Mark emails as SEEN | `email_service.py`, `test_email_service.py` |
| 3 | Re-enable custom commands | `daemon.py`, `test_daemon.py` |
| 4 | Integration tests | `test_integration.py` |
| 5 | Final verification | All files |

## Security Considerations

- **Blacklist patterns** cover common dangerous operations
- **1000 char limit** prevents buffer overflow attempts
- **SEEN flag** provides natural deduplication at IMAP level
- **`_processed_message_ids`** retained as secondary deduplication
