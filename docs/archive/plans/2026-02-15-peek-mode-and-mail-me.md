# PEEK Mode and "mail me" Handshake Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Implement PEEK mode for non-destructive email reading and "mail me" handshake protocol to enable seamless Daemon-to-MCP channel switching.

**Architecture:**
1. PEEK mode: Change IMAP fetch to use BODY.PEEK[], return message numbers to callers, let them decide when to mark as read
2. "mail me" handshake: Daemon receives "mail me" reply → injects "No" → waits → injects wake-up message → Claude calls MCP ask_user_and_wait

**Tech Stack:** Python 3.9+, imaplib, existing email_service.py, daemon.py, email_parser.py

---

## Task 1: PEEK Mode - Update EmailReceiver.fetch_unread_replies

**Files:**
- Modify: `src/claude_remote_control/email_service.py:151-205`
- Modify: `tests/test_email_service.py:206-267`

**Step 1: Write the failing test**

Add to `tests/test_email_service.py`:

```python
class TestEmailReceiverPeekMode:
    """Tests for PEEK mode in email fetching."""

    def test_uses_peek_mode_not_regular_fetch(self, mock_imap):
        """Test that fetch uses BODY.PEEK[] instead of RFC822."""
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
        mock_imap_instance.fetch.return_value = ('OK', [(b'1 (BODY[] {100}', b'From: sender@example.com\nSubject: Test\nMessage-ID: <msg123@test.com>\n\nyes')])
        mock_imap_instance.select.return_value = ('OK', [])
        mock_imap_instance.close.return_value = None
        mock_imap_instance.logout.return_value = None

        mock_imap.return_value = mock_imap_instance

        receiver.fetch_unread_replies()

        # Verify fetch was called with PEEK
        fetch_call = mock_imap_instance.fetch.call_args
        assert fetch_call is not None
        # fetch should use BODY.PEEK[] not RFC822
        assert 'PEEK' in str(fetch_call[0][1]).upper()

    def test_returns_message_number_for_manual_marking(self, mock_imap):
        """Test that replies include message_num for caller to mark as read."""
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

        mock_imap_instance = MagicMock()
        mock_imap_instance.search.return_value = ('OK', [b'1 2'])
        mock_imap_instance.fetch.return_value = ('OK', [(b'1 (BODY[] {50}', b'From: test@example.com\nSubject: Test\n\nbody'), b')'])
        mock_imap_instance.select.return_value = ('OK', [])
        mock_imap_instance.close.return_value = None
        mock_imap_instance.logout.return_value = None

        mock_imap.return_value = mock_imap_instance

        replies = receiver.fetch_unread_replies()

        # Each reply should have message_num
        assert len(replies) >= 1
        for reply in replies:
            assert 'message_num' in reply
            assert reply['message_num'] is not None

    def test_does_not_auto_mark_as_seen(self, mock_imap):
        """Test that fetch_unread_replies does NOT automatically mark emails as SEEN."""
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

        mock_imap_instance = MagicMock()
        mock_imap_instance.search.return_value = ('OK', [b'1'])
        mock_imap_instance.fetch.return_value = ('OK', [(b'1 (BODY[] {50}', b'From: test@example.com\nSubject: Test\n\nyes'), b')'])
        mock_imap_instance.select.return_value = ('OK', [])
        mock_imap_instance.close.return_value = None
        mock_imap_instance.logout.return_value = None

        mock_imap.return_value = mock_imap_instance

        receiver.fetch_unread_replies()

        # Store should NOT be called - no auto-marking
        mock_imap_instance.store.assert_not_called()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_email_service.py::TestEmailReceiverPeekMode -v`
Expected: FAIL (PEEK not in fetch call, message_num not returned, auto-marking still happens)

**Step 3: Write minimal implementation**

Modify `src/claude_remote_control/email_service.py`:

```python
# In class EmailReceiver, method fetch_unread_replies (lines 151-205)
# Replace the entire method with:

def fetch_unread_replies(self, since_uid: Optional[str] = None) -> list[dict]:
    """Fetch unread email replies using PEEK mode.

    Uses BODY.PEEK[] to read content without marking as SEEN.
    Returns message_num in each reply for caller to mark as read later.
    """
    replies = []
    context = ssl.create_default_context()

    import sys
    if sys.version_info >= (3, 12):
        imap = imaplib.IMAP4_SSL(
            self.config.imap_host,
            self.config.imap_port,
            ssl_context=context
        )
    else:
        imap = imaplib.IMAP4_SSL(
            self.config.imap_host,
            self.config.imap_port
        )

    try:
        imap.login(self.config.user, self.config.password)
        imap.select('INBOX')

        # Search for unread messages from last 1 day
        since_date = (datetime.now() - timedelta(days=1)).strftime("%d-%b-%Y")
        status, messages = imap.search(None, 'UNSEEN', f'SINCE {since_date}')
        if status != 'OK':
            return replies

        for num in messages[0].split():
            # Use BODY.PEEK[] to read without marking as SEEN
            status, data = imap.fetch(num, '(BODY.PEEK[])')
            if status != 'OK':
                continue

            raw_email = data[0][1]
            msg = email.message_from_bytes(raw_email)

            # Extract relevant info
            reply = self._parse_email(msg)
            if reply:
                # Add message number for later marking
                reply['message_num'] = num
                replies.append(reply)
                # NOTE: Do NOT mark as SEEN here - let caller decide

    finally:
        try:
            imap.close()
        except:
            pass
        try:
            imap.logout()
        except:
            pass

    return replies
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_email_service.py::TestEmailReceiverPeekMode -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/email_service.py tests/test_email_service.py
git commit -m "feat(email): use PEEK mode for non-destructive email reading

- Change fetch from RFC822 to BODY.PEEK[]
- Return message_num in replies for manual marking
- Remove auto-marking as SEEN"
```

---

## Task 2: PEEK Mode - Add mark_as_seen method

**Files:**
- Modify: `src/claude_remote_control/email_service.py`
- Modify: `tests/test_email_service.py`

**Step 1: Write the failing test**

Add to `tests/test_email_service.py`:

```python
class TestEmailReceiverMarkAsSeen:
    """Tests for mark_as_seen method."""

    def test_mark_as_seen_calls_store(self, mock_imap):
        """Test that mark_as_seen calls IMAP store with correct flags."""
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

        mock_imap_instance = MagicMock()
        mock_imap_instance.select.return_value = ('OK', [])
        mock_imap_instance.store.return_value = ('OK', [])
        mock_imap_instance.close.return_value = None
        mock_imap_instance.logout.return_value = None

        mock_imap.return_value = mock_imap_instance

        receiver.mark_as_seen(b'123')

        mock_imap_instance.store.assert_called_once_with(b'123', '+FLAGS', '\\Seen')

    def test_mark_as_seen_handles_multiple_messages(self, mock_imap):
        """Test marking multiple messages as seen."""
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

        mock_imap_instance = MagicMock()
        mock_imap_instance.select.return_value = ('OK', [])
        mock_imap_instance.store.return_value = ('OK', [])
        mock_imap_instance.close.return_value = None
        mock_imap_instance.logout.return_value = None

        mock_imap.return_value = mock_imap_instance

        receiver.mark_as_seen([b'1', b'2', b'3'])

        assert mock_imap_instance.store.call_count == 3
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_email_service.py::TestEmailReceiverMarkAsSeen -v`
Expected: FAIL (mark_as_seen method doesn't exist)

**Step 3: Write minimal implementation**

Add to `src/claude_remote_control/email_service.py` in `EmailReceiver` class:

```python
def mark_as_seen(self, message_nums) -> bool:
    """Mark specific messages as SEEN.

    Args:
        message_nums: Single message number (bytes) or list of message numbers

    Returns:
        True if successful, False otherwise
    """
    if isinstance(message_nums, (bytes, str)):
        message_nums = [message_nums]

    if not message_nums:
        return True

    context = ssl.create_default_context()

    import sys
    if sys.version_info >= (3, 12):
        imap = imaplib.IMAP4_SSL(
            self.config.imap_host,
            self.config.imap_port,
            ssl_context=context
        )
    else:
        imap = imaplib.IMAP4_SSL(
            self.config.imap_host,
            self.config.imap_port
        )

    try:
        imap.login(self.config.user, self.config.password)
        imap.select('INBOX')

        for num in message_nums:
            imap.store(num, '+FLAGS', '\\Seen')

        return True

    except Exception as e:
        return False

    finally:
        try:
            imap.close()
        except:
            pass
        try:
            imap.logout()
        except:
            pass
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_email_service.py::TestEmailReceiverMarkAsSeen -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/email_service.py tests/test_email_service.py
git commit -m "feat(email): add mark_as_seen method for manual SEEN flagging"
```

---

## Task 3: PEEK Mode - Update Daemon to use mark_as_seen

**Files:**
- Modify: `src/claude_remote_control/daemon.py:110-198`
- Modify: `tests/test_daemon.py`

**Step 1: Write the failing test**

Add to `tests/test_daemon.py`:

```python
class TestDaemonPeekMode:
    """Tests for Daemon using PEEK mode correctly."""

    def test_daemon_marks_processed_email_as_seen(self, tmp_path, mock_imap):
        """Test that Daemon marks emails as seen only after processing."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="password"
            ),
            receiver_email="user@test.com"
        )

        # Create a pending request
        state_manager = StateManager(tmp_path)
        request = PermissionRequest(
            id="perm_abc123",
            type="permission",
            status="pending",
            session_id="test-session",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            screen_hash="hash",
            request={"tool": "Bash", "command": "ls"},
            tmux_session="test-session"
        )
        state_manager.save_request(request)

        daemon = Daemon(config, tmp_path)

        # Mock email reply with perm_abc123
        mock_imap_instance = MagicMock()
        mock_imap_instance.search.return_value = ('OK', [b'1'])
        mock_imap_instance.fetch.return_value = ('OK', [(b'1 (BODY[] {100}', b'From: user@test.com\nSubject: Re: #perm_abc123\n\nyes'), b')'])
        mock_imap_instance.select.return_value = ('OK', [])
        mock_imap_instance.store.return_value = ('OK', [])
        mock_imap_instance.close.return_value = None
        mock_imap_instance.logout.return_value = None
        mock_imap.return_value = mock_imap_instance

        # Mock tmux
        with patch.object(daemon.tmux, 'capture_pane', return_value='1. Yes\n2. No'):
            with patch.object(daemon.tmux, 'send_keys'):
                daemon._poll_and_process()

        # After processing, email should be marked as seen
        mock_imap_instance.store.assert_called()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_daemon.py::TestDaemonPeekMode -v`
Expected: FAIL (Daemon doesn't call mark_as_seen after processing)

**Step 3: Write minimal implementation**

Modify `src/claude_remote_control/daemon.py`:

```python
# In _process_reply method, after successful handling, add:

def _process_reply(self, reply: dict):
    """Process a single email reply."""
    message_id = reply.get('message_id', '')
    message_num = reply.get('message_num')  # Get PEEK message number
    from_addr = reply.get('from', '')
    # ... existing validation code ...

    # After successful command handling, mark email as seen
    if message_num and cmd_type in ('yes', 'no', 'always', 'custom'):
        self.email_receiver.mark_as_seen(message_num)
        logger.info(f"Marked email {message_num} as seen after processing {cmd_type}")
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_daemon.py::TestDaemonPeekMode -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/daemon.py tests/test_daemon.py
git commit -m "feat(daemon): mark emails as seen only after successful processing"
```

---

## Task 4: "mail me" - Add command extraction

**Files:**
- Modify: `src/claude_remote_control/email_parser.py:48-72`
- Modify: `tests/test_email_parser.py`

**Step 1: Write the failing test**

Add to `tests/test_email_parser.py`:

```python
def test_extract_command_mail_me():
    """Test that 'mail me' is extracted correctly."""
    content = "mail me"
    cmd = extract_command(content)
    assert cmd == ("mail_me", None)


def test_extract_command_mail_me_with_context():
    """Test that 'mail me' is extracted from a sentence."""
    content = "please mail me about this"
    cmd = extract_command(content)
    assert cmd == ("mail_me", None)


def test_extract_command_priority_no_over_mail_me():
    """Test that 'no' has higher priority than 'mail me'."""
    content = "no mail me"
    cmd = extract_command(content)
    assert cmd == ("no", None)
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_email_parser.py::test_extract_command_mail_me -v`
Expected: FAIL (mail_me not recognized, returns 'custom')

**Step 3: Write minimal implementation**

Modify `src/claude_remote_control/email_parser.py`:

```python
def extract_command(content: str) -> Tuple[str, Optional[str]]:
    """Extract command type and argument from cleaned content.

    Priority: no > yes > always > mail_me > status > custom

    Returns:
        Tuple of (command_type, argument)
    """
    content_lower = content.lower().strip()

    # Priority order: no > yes > always > mail_me
    if 'no' in content_lower:
        return 'no', None

    if 'yes' in content_lower:
        return 'yes', None

    if 'always' in content_lower:
        return 'always', None

    if 'mail me' in content_lower:
        return 'mail_me', None

    if content_lower == 'status':
        return 'status', None

    # Everything else is treated as a custom command
    return 'custom', content
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_email_parser.py -v`
Expected: PASS (all tests)

**Step 5: Commit**

```bash
git add src/claude_remote_control/email_parser.py tests/test_email_parser.py
git commit -m "feat(parser): add 'mail me' command extraction"
```

---

## Task 5: "mail me" - Add _handle_mail_me to Daemon

**Files:**
- Modify: `src/claude_remote_control/daemon.py:180-198`
- Modify: `tests/test_daemon.py`

**Step 1: Write the failing test**

Add to `tests/test_daemon.py`:

```python
class TestDaemonMailMe:
    """Tests for mail me handshake protocol."""

    def test_handle_mail_me_injects_no_and_wakeup(self, tmp_path):
        """Test that mail me injects No option and wake-up message."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="password"
            ),
            receiver_email="user@test.com"
        )

        state_manager = StateManager(tmp_path)
        request = PermissionRequest(
            id="perm_abc123",
            type="permission",
            status="pending",
            session_id="test-session",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            screen_hash="hash",
            request={"tool": "Bash", "command": "ls"},
            tmux_session="test-session"
        )
        state_manager.save_request(request)

        daemon = Daemon(config, tmp_path)

        # Mock tmux
        with patch.object(daemon.tmux, 'capture_pane', return_value='1. Yes\n2. No\n3. Always'):
            with patch.object(daemon.tmux, 'send_keys') as mock_send:
                daemon._handle_mail_me("perm_abc123")

                # Should send '2' (No option)
                assert any('2' in str(call) for call in mock_send.call_args_list)

    def test_handle_mail_me_injects_wakeup_message(self, tmp_path):
        """Test that mail me injects wake-up message after No."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="password"
            ),
            receiver_email="user@test.com"
        )

        daemon = Daemon(config, tmp_path)

        # Create request with tmux session
        state_manager = StateManager(tmp_path)
        request = PermissionRequest(
            id="perm_test",
            type="permission",
            status="pending",
            session_id="test-session",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            screen_hash="hash",
            request={"tool": "Bash"},
            tmux_session="test-session"
        )
        state_manager.save_request(request)

        with patch.object(daemon.tmux, 'capture_pane', return_value='1. Yes\n2. No'):
            with patch.object(daemon.tmux, 'send_keys') as mock_send:
                daemon._handle_mail_me("perm_test")

                # Check that wake-up message was sent
                wakeup_sent = False
                for call in mock_send.call_args_list:
                    if call[0] and 'Remote System' in str(call[0]):
                        wakeup_sent = True
                        break
                assert wakeup_sent, "Wake-up message should be sent"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_daemon.py::TestDaemonMailMe -v`
Expected: FAIL (_handle_mail_me doesn't exist)

**Step 3: Write minimal implementation**

Add to `src/claude_remote_control/daemon.py`:

```python
# Add import at top
import time

# Add new method after _handle_custom_command
def _handle_mail_me(self, request_id: Optional[str] = None):
    """Handle 'mail me' command - trigger email dialogue channel.

    This implements the mail me handshake protocol:
    1. Inject 'No' to dismiss the permission prompt
    2. Wait for REPL to recover
    3. Inject wake-up message for Claude to call MCP ask_user_and_wait
    """
    logger.info(f"=== _handle_mail_me called with request_id: {request_id} ===")

    # Get the specific request
    if request_id:
        request = self.state_manager.load_request(request_id)
    else:
        pending = self.state_manager.list_pending_requests()
        request = pending[0] if pending else None

    if not request or not request.is_pending():
        logger.warning("No valid pending request for mail me command")
        return

    logger.info(f"Processing mail me for request: {request.id}")

    # Get tmux session
    tmux_session_id = request.tmux_session_id or request.tmux_session

    try:
        # Step 1: Find and inject 'No' option
        screen_content = self.tmux.capture_pane(tmux_session_id, lines=50)
        option_num = self._find_option_number(screen_content, "No")

        if option_num:
            logger.info(f"Found 'No' at option {option_num}, sending to {tmux_session_id}")
            self.tmux.send_keys(tmux_session_id, option_num, enter=False)
        else:
            logger.warning("Cannot find 'No' option, proceeding anyway")

        # Step 2: Wait for REPL to recover
        time.sleep(1.5)

        # Step 3: Inject wake-up message
        wakeup_message = """[Remote System] User requested email communication via "mail me".
Please summarize current context and use ask_user_and_wait to contact user."""

        logger.info(f"Injecting wake-up message to {tmux_session_id}")
        self.tmux.send_keys(tmux_session_id, wakeup_message, enter=True)

        # Mark request as denied (since we sent No)
        request.status = 'denied'
        self.state_manager.save_request(request)
        logger.info(f"Mail me handshake completed for request {request.id}")

    except Exception as e:
        logger.error(f"Error handling mail me command: {e}")
```

Also update `_process_reply` to call `_handle_mail_me`:

```python
# In _process_reply method, add elif for mail_me:
elif cmd_type == 'mail_me':
    self._handle_mail_me(matched_request_id)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_daemon.py::TestDaemonMailMe -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/daemon.py tests/test_daemon.py
git commit -m "feat(daemon): implement mail me handshake protocol

- Add _handle_mail_me to inject No + wake-up message
- Inject 'Remote System' wake-up for Claude to see
- Wait 1.5s for REPL recovery between actions"
```

---

## Task 6: "mail me" - Update permission request email template

**Files:**
- Modify: `src/claude_remote_control/hooks/permission_request.py:200-215`

**Step 1: Update email template**

Modify the email body in `src/claude_remote_control/hooks/permission_request.py`:

```python
body = f"""[Claude Remote Control] 权限请求 #{request_id}

时间: {request.created_at.strftime('%Y-%m-%d %H:%M:%S')}
工具: {tool}{chr(10) + tool_details if tool_details else ''}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
当前终端内容（最后 100 行）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{screen_content}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

回复 yes 批准
回复 no 拒绝
回复 always 总是批准（添加到白名单）
回复 mail me 拒绝并通过邮件与 Claude 沟通
"""
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/hooks/permission_request.py
git commit -m "feat(hooks): add 'mail me' option to permission request email"
```

---

## Task 7: PEEK Mode - Update MCP to use mark_as_seen

**Files:**
- Modify: `src/claude_remote_control/mcps/remote_control.py:109-136`
- Create: `tests/test_mcp_server.py` (if not exists) or modify existing

**Step 1: Write the failing test**

Add to `tests/test_mcp_server.py`:

```python
class TestMCPPeekMode:
    """Tests for MCP using PEEK mode correctly."""

    def test_mcp_marks_processed_email_as_seen(self, monkeypatch):
        """Test that MCP marks emails as seen only after processing."""
        from claude_remote_control.mcps.remote_control import _send_email_and_wait

        # This is an integration test - mark as skip if no real email config
        pytest.skip("Integration test - requires real email config")
```

**Step 2: Update MCP implementation**

Modify `src/claude_remote_control/mcps/remote_control.py`:

```python
# In _send_email_and_wait function, update the polling loop:

def _send_email_and_wait(
    question: str,
    context: Optional[str] = None,
    timeout_minutes: int = 60
) -> str:
    # ... existing code until polling loop ...

    receiver = EmailReceiver(config.email)
    start_time = time.time()
    timeout_seconds = timeout_minutes * 60
    poll_count = 0
    FAST_POLL_INTERVAL = 20
    FAST_POLL_COUNT = 6
    SLOW_POLL_INTERVAL = 60

    while time.time() - start_time < timeout_seconds:
        replies = receiver.fetch_unread_replies()

        for reply in replies:
            # Check if this is a reply to our ticket
            reply_subject = reply.get("subject", "")
            message_num = reply.get("message_num")
            if f"#{ticket_id}" in reply_subject or ticket_id in reply_subject:
                # Use email_parser to clean the reply content
                raw_body = reply.get("body", "")
                result = parse_reply_content(raw_body)

                # Mark as seen after successful processing
                if message_num:
                    receiver.mark_as_seen(message_num)

                return result

        # Adaptive polling interval
        poll_count += 1
        if poll_count <= FAST_POLL_COUNT:
            time.sleep(FAST_POLL_INTERVAL)
        else:
            time.sleep(SLOW_POLL_INTERVAL)

    raise TimeoutError(
        f"用户在 {timeout_minutes} 分钟内未回复 (ticket: {ticket_id})"
    )
```

**Step 3: Run tests**

Run: `pytest tests/test_mcp_server.py -v`
Expected: PASS

**Step 4: Commit**

```bash
git add src/claude_remote_control/mcps/remote_control.py tests/test_mcp_server.py
git commit -m "feat(mcp): mark emails as seen only after successful processing"
```

---

## Task 8: Run full test suite and verify

**Step 1: Run all tests**

Run: `pytest tests/ -v`
Expected: All tests PASS

**Step 2: Manual integration test**

1. Start daemon: `claude-remote-control start`
2. Trigger a permission request
3. Reply "mail me" to the email
4. Verify:
   - Daemon injects "No" to dismiss prompt
   - Wake-up message appears in tmux
   - Email is marked as seen only after processing

**Step 3: Final commit**

```bash
git add -A
git commit -m "feat: complete PEEK mode and mail me handshake implementation

PEEK Mode:
- Use BODY.PEEK[] for non-destructive email reading
- Add mark_as_seen() method for manual SEEN flagging
- Daemon and MCP only mark emails as seen after successful processing

Mail Me Handshake:
- Add 'mail me' command extraction in email_parser
- Add _handle_mail_me() to inject No + wake-up message
- Update permission email template with mail me option

This enables seamless channel switching between Daemon (permissions)
and MCP (email dialogue) without email state conflicts."
```

---

## Summary

| Task | Description | Key Files |
|------|-------------|-----------|
| 1 | PEEK Mode - Update fetch_unread_replies | `email_service.py` |
| 2 | PEEK Mode - Add mark_as_seen method | `email_service.py` |
| 3 | PEEK Mode - Update Daemon | `daemon.py` |
| 4 | mail me - Add command extraction | `email_parser.py` |
| 5 | mail me - Add _handle_mail_me | `daemon.py` |
| 6 | mail me - Update email template | `permission_request.py` |
| 7 | PEEK Mode - Update MCP | `remote_control.py` |
| 8 | Full test suite | All tests |
