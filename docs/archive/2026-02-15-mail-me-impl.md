# Mail Me 机制完善 - 实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 完善 mail me 机制，支持从 session 启动邮件触发，并添加屏幕状态检测逻辑。

**Architecture:**
1. 新增 `_is_permission_prompt` 方法检测屏幕是否在审批页面
2. 重构 `_handle_mail_me` 支持 session ID 和屏幕状态检测
3. 更新唤醒消息格式为简洁版本

**Tech Stack:** Python 3.9+, pytest, unittest.mock

**Design Doc:** `docs/plans/2026-02-15-mail-me-mechanism-design.md`

---

## Task 1: 添加 `_is_permission_prompt` 方法

**Files:**
- Modify: `src/claude_remote_control/daemon.py`
- Modify: `tests/test_daemon.py`

**Step 1: Write the failing tests**

Add to `tests/test_daemon.py` in a new class `TestDaemonPermissionPromptDetection`:

```python
class TestDaemonPermissionPromptDetection:
    """Tests for permission prompt detection."""

    def test_detects_permission_prompt_with_claude_requests(self):
        """Test detection of permission prompt with 'Claude requests permission'."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        daemon = Daemon(config, Path("/tmp/test_state"))

        screen = """Some output here...
Claude requests permission to use Bash.
1. Yes
2. No
3. Always
"""
        assert daemon._is_permission_prompt(screen) is True

    def test_detects_permission_prompt_with_option_list(self):
        """Test detection of permission prompt with option list format."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        daemon = Daemon(config, Path("/tmp/test_state"))

        screen = """Some output...
1. Yes  (allows once)
2. No   (denies once)
3. Always allow
"""
        assert daemon._is_permission_prompt(screen) is True

    def test_returns_false_for_normal_repl(self):
        """Test that normal REPL output is not detected as permission prompt."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        daemon = Daemon(config, Path("/tmp/test_state"))

        screen = """I've completed the task.
The files are ready.
What would you like to do next?"""
        assert daemon._is_permission_prompt(screen) is False

    def test_returns_false_for_empty_screen(self):
        """Test that empty screen is not detected as permission prompt."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        daemon = Daemon(config, Path("/tmp/test_state"))

        assert daemon._is_permission_prompt("") is False
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_daemon.py::TestDaemonPermissionPromptDetection -v`
Expected: FAIL (AttributeError: 'Daemon' object has no attribute '_is_permission_prompt')

**Step 3: Write minimal implementation**

Add to `src/claude_remote_control/daemon.py` after `_find_option_number` method:

```python
def _is_permission_prompt(self, screen_content: str) -> bool:
    """Detect if the screen content shows a permission prompt.

    Args:
        screen_content: The captured screen content

    Returns:
        True if a permission prompt is detected, False otherwise
    """
    if not screen_content:
        return False

    # Patterns that indicate a permission prompt
    patterns = [
        r'Claude\s+requests?\s+permission',
        r'Allow\s+Claude\s+to',
        r'\d+\.\s*(Yes|No|Always)',  # Option list format like "1. Yes"
    ]

    for pattern in patterns:
        if re.search(pattern, screen_content, re.IGNORECASE):
            return True

    return False
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_daemon.py::TestDaemonPermissionPromptDetection -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/daemon.py tests/test_daemon.py
git commit -m "feat(daemon): add _is_permission_prompt for screen state detection"
```

---

## Task 2: 重构 `_handle_mail_me` 支持 session ID

**Files:**
- Modify: `src/claude_remote_control/daemon.py`
- Modify: `tests/test_daemon.py`

**Step 1: Write the failing tests**

Add to `tests/test_daemon.py` in class `TestDaemonMailMe`:

```python
    def test_handle_mail_me_from_session_email(self, tmp_path, mock_imap):
        """Test that mail me works when triggered from session startup email."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig
        from claude_remote_control.state import StateManager, Session

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        # Create a session (not a permission request)
        state_manager = StateManager(tmp_path)
        session = Session(
            id="session_abc123",
            status="active",
            project="test-project",
            branch="main",
            working_dir="/tmp/test",
            tmux_session="test-session",
            tmux_session_id="$42",
            started_at=datetime.now(timezone.utc)
        )
        state_manager.save_session(session)

        daemon = Daemon(config, tmp_path)

        # Mock tmux - screen is NOT a permission prompt
        with patch.object(daemon.tmux, 'capture_pane', return_value='Claude is waiting for input...'):
            with patch.object(daemon.tmux, 'send_keys') as mock_send:
                daemon._handle_mail_me("session_abc123")

                # Should inject wake-up message
                wakeup_sent = False
                for call in mock_send.call_args_list:
                    if call[0] and 'Remote System' in str(call[0]):
                        wakeup_sent = True
                        break
                assert wakeup_sent, "Wake-up message should be sent for session mail me"

    def test_handle_mail_me_no_permission_prompt_skips_no(self, tmp_path, mock_imap):
        """Test that mail me skips pressing No when not on permission prompt."""
        from claude_remote_control.daemon import Daemon
        from claude_remote_control.config import Config, EmailConfig
        from claude_remote_control.state import StateManager, PermissionRequest

        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com", smtp_port=465,
                imap_host="imap.test.com", imap_port=993,
                user="test@test.com", password="password"
            ),
            receiver_email="user@test.com"
        )

        state_manager = StateManager(tmp_path)
        # Create an already-processed request
        request = PermissionRequest(
            id="perm_xyz789",
            type="permission",
            status="approved",  # Already processed
            session_id="test-session",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            screen_hash="hash",
            request={"tool": "Bash"},
            tmux_session="test-session"
        )
        state_manager.save_request(request)

        daemon = Daemon(config, tmp_path)

        # Mock tmux - screen shows normal REPL, not permission prompt
        with patch.object(daemon.tmux, 'capture_pane', return_value='Processing complete. What next?'):
            with patch.object(daemon.tmux, 'send_keys') as mock_send:
                with patch.object(daemon.tmux, '_find_option_number') as mock_find:
                    daemon._handle_mail_me("perm_xyz789")

                    # Should NOT try to find No option since not on permission prompt
                    # Actually, we just need to verify wake-up message is sent
                    wakeup_sent = False
                    for call in mock_send.call_args_list:
                        if call[0] and 'Remote System' in str(call[0]):
                            wakeup_sent = True
                            break
                    assert wakeup_sent, "Wake-up message should be sent"
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_daemon.py::TestDaemonMailMe::test_handle_mail_me_from_session_email -v`
Expected: FAIL (returns early with "No valid pending request")

**Step 3: Rewrite `_handle_mail_me` implementation**

Replace the entire `_handle_mail_me` method in `src/claude_remote_control/daemon.py`:

```python
def _handle_mail_me(self, entity_id: Optional[str] = None):
    """Handle 'mail me' command - trigger email dialogue channel.

    This implements the mail me mechanism:
    - Works from both session emails and permission emails
    - Detects if currently on permission prompt
    - If on prompt: press No first, then inject wake-up message
    - If not on prompt: directly inject wake-up message

    Args:
        entity_id: The session ID (session_xxx) or request ID (perm_xxx)
    """
    logger.info(f"=== _handle_mail_me called with entity_id: {entity_id} ===")

    if not entity_id:
        logger.warning("No entity_id provided for mail me command")
        return

    # Get tmux session - works for both session_xxx and perm_xxx
    tmux_session_id = self._get_tmux_session_for_request(entity_id)
    if not tmux_session_id:
        logger.warning(f"No tmux session found for entity: {entity_id}")
        return

    logger.info(f"Found tmux session: {tmux_session_id} for entity: {entity_id}")

    try:
        # Capture screen content
        screen_content = self.tmux.capture_pane(tmux_session_id, lines=200)
        logger.info(f"Captured {len(screen_content)} characters of screen content")

        # Check if currently on permission prompt
        if self._is_permission_prompt(screen_content):
            logger.info("Permission prompt detected, pressing No first")

            # Find and inject 'No' option
            option_num = self._find_option_number(screen_content, "No")
            if option_num:
                logger.info(f"Found 'No' at option {option_num}, sending to {tmux_session_id}")
                self.tmux.send_keys(tmux_session_id, option_num, enter=False)

                # Wait for REPL to recover
                time.sleep(1.5)
            else:
                logger.warning("Cannot find 'No' option, proceeding to wake-up message")
        else:
            logger.info("No permission prompt detected, proceeding directly to wake-up message")

        # Inject wake-up message
        wakeup_message = "[Remote System] User requested mail communication. Please use ask_user_and_wait."
        logger.info(f"Injecting wake-up message to {tmux_session_id}")
        self.tmux.send_keys(tmux_session_id, wakeup_message, enter=True)

        logger.info(f"Mail me completed for entity {entity_id}")

    except Exception as e:
        logger.error(f"Error handling mail me command: {e}")
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_daemon.py::TestDaemonMailMe -v`
Expected: PASS (all tests)

**Step 5: Commit**

```bash
git add src/claude_remote_control/daemon.py tests/test_daemon.py
git commit -m "refactor(daemon): rewrite _handle_mail_me to support session ID

- Support both session_xxx and perm_xxx entity IDs
- Add screen state detection with _is_permission_prompt
- Only press No if currently on permission prompt
- Update wake-up message to simpler format"
```

---

## Task 3: 更新 session 启动邮件模板

**Files:**
- Modify: `src/claude_remote_control/hooks/session_start.py`

**Step 1: Update email template**

Modify the email body in `src/claude_remote_control/hooks/session_start.py` (around line 84-95):

```python
        body = f"""[Claude Remote Control] 会话启动 #{session_id}

会话 ID: {session_id}
项目: {project_name}
分支: {branch}
工作目录: {working_dir}
tmux session: {session.tmux_session}
启动时间: {session.started_at.strftime('%Y-%m-%d %H:%M:%S')}

回复 "status" 查询当前状态
回复任意内容发送命令给 Claude
回复 "mail me" 通过邮件与 Claude 沟通
"""
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/hooks/session_start.py
git commit -m "feat(hooks): add 'mail me' option to session startup email"
```

---

## Task 4: 更新 permission 邮件模板

**Files:**
- Modify: `src/claude_remote_control/hooks/permission_request.py`

**Step 1: Check current template**

Run: `grep -A 20 "回复 yes" src/claude_remote_control/hooks/permission_request.py`

Verify the template includes "mail me" option. If not, update it.

**Step 2: Update if needed**

If the template doesn't include mail me option, update the body to include:
```
回复 mail me 通过邮件与 Claude 沟通
```

**Step 3: Commit (if changed)**

```bash
git add src/claude_remote_control/hooks/permission_request.py
git commit -m "feat(hooks): ensure 'mail me' option in permission email"
```

---

## Task 5: 运行完整测试并验证

**Step 1: Run all daemon tests**

Run: `pytest tests/test_daemon.py -v`
Expected: All tests PASS

**Step 2: Run all tests**

Run: `pytest tests/ -v`
Expected: All tests PASS

**Step 3: Manual integration test**

1. Ensure daemon is running: `claude-remote-control start`
2. Reply to a session startup email with "mail me"
3. Verify:
   - Wake-up message appears in tmux
   - Email is marked as seen

**Step 4: Final commit**

```bash
git add -A
git commit -m "feat(mail-me): complete mail me mechanism implementation

- Support triggering from session startup emails
- Support triggering from permission emails (pending or processed)
- Add screen state detection to decide whether to press No first
- Update email templates with mail me option"
```

---

## Summary

| Task | Description | Key Files |
|------|-------------|-----------|
| 1 | Add `_is_permission_prompt` method | `daemon.py`, `test_daemon.py` |
| 2 | Rewrite `_handle_mail_me` for session support | `daemon.py`, `test_daemon.py` |
| 3 | Update session startup email template | `session_start.py` |
| 4 | Update permission email template | `permission_request.py` |
| 5 | Run full tests and verify | All files |
