# Smart Option Mapping Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Implement intelligent option mapping that detects keywords (yes/no/always) in email replies and maps them to the correct menu option numbers dynamically.

**Architecture:** Capture screen content when processing email replies, parse option numbers using regex, send the mapped number (without Enter key) to tmux using session IDs.

**Tech Stack:** Python, tmux, regex, dataclasses

---

## Task 1: Update Data Models

**Files:**
- Modify: `src/claude_remote_control/state.py:9-20` (Session dataclass)
- Modify: `src/claude_remote_control/state.py:45-56` (PermissionRequest dataclass)
- Test: `tests/test_state.py`

**Step 1: Write the failing test for Session.tmux_session_id**

```python
# tests/test_state.py
def test_session_has_tmux_session_id():
    """Test that Session includes tmux_session_id field."""
    from claude_remote_control.state import Session
    from datetime import datetime, timezone

    session = Session(
        id="test_123",
        status="active",
        project="test",
        branch="main",
        working_dir="/tmp",
        tmux_session="test_session",
        tmux_session_id="$35",
        started_at=datetime.now(timezone.utc)
    )

    assert session.tmux_session == "test_session"
    assert session.tmux_session_id == "$35"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_state.py::test_session_has_tmux_session_id -v`
Expected: FAIL with "Session got an unexpected keyword argument 'tmux_session_id'"

**Step 3: Add tmux_session_id to Session dataclass**

```python
# src/claude_remote_control/state.py:9-21
@dataclass
class Session:
    id: str
    status: str  # active, waiting_permission, stopped
    project: str
    branch: str
    working_dir: str
    tmux_session: str  # session name for debug
    tmux_session_id: Optional[str] = None  # session id (e.g., $35) for internal use
    started_at: datetime
    stopped_at: Optional[datetime] = None
    dnd_until: Optional[datetime] = None
    email_thread_id: Optional[str] = None
```

**Step 4: Update Session.from_dict to handle tmux_session_id**

```python
# src/claude_remote_control/state.py:30-41 (in from_dict method)
@classmethod
def from_dict(cls, data: dict) -> "Session":
    return cls(
        id=data["id"],
        status=data["status"],
        project=data["project"],
        branch=data["branch"],
        working_dir=data["working_dir"],
        tmux_session=data["tmux_session"],
        tmux_session_id=data.get("tmux_session_id"),
        started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
        stopped_at=datetime.fromisoformat(data["stopped_at"]) if data.get("stopped_at") else None,
        dnd_until=datetime.fromisoformat(data["dnd_until"]) if data.get("dnd_until") else None,
        email_thread_id=data.get("email_thread_id")
    )
```

**Step 5: Run test to verify it passes**

Run: `pytest tests/test_state.py::test_session_has_tmux_session_id -v`
Expected: PASS

**Step 6: Write the failing test for PermissionRequest fields**

```python
# tests/test_state.py
def test_permission_request_has_tmux_fields():
    """Test that PermissionRequest includes tmux session fields."""
    from claude_remote_control.state import PermissionRequest
    from datetime import datetime, timezone, timedelta

    now = datetime.now(timezone.utc)
    request = PermissionRequest(
        id="perm_123",
        type="permission",
        status="pending",
        session_id="session_123",
        created_at=now,
        expires_at=now + timedelta(hours=2),
        screen_hash="abc123",
        request={"tool": "Bash", "command": "ls"},
        tmux_session="test_session",
        tmux_session_id="$35"
    )

    assert request.tmux_session == "test_session"
    assert request.tmux_session_id == "$35"
```

**Step 7: Run test to verify it fails**

Run: `pytest tests/test_state.py::test_permission_request_has_tmux_fields -v`
Expected: FAIL

**Step 8: Add fields to PermissionRequest dataclass**

```python
# src/claude_remote_control/state.py:45-56
@dataclass
class PermissionRequest:
    id: str
    type: str  # permission
    status: str  # pending, approved, denied
    session_id: str
    created_at: datetime
    expires_at: datetime
    screen_hash: str
    request: dict  # {tool, command/description, cwd}
    tmux_session: Optional[str] = None  # session name for debug
    tmux_session_id: Optional[str] = None  # session id for internal use
    resolved_at: Optional[datetime] = None
    email_thread_id: Optional[str] = None
```

**Step 9: Update PermissionRequest.from_dict**

```python
# src/claude_remote_control/state.py:66-79
@classmethod
def from_dict(cls, data: dict) -> "PermissionRequest":
    return cls(
        id=data["id"],
        type=data["type"],
        status=data["status"],
        session_id=data["session_id"],
        created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else None,
        expires_at=datetime.fromisoformat(data["expires_at"]) if data.get("expires_at") else None,
        screen_hash=data["screen_hash"],
        request=data["request"],
        tmux_session=data.get("tmux_session"),
        tmux_session_id=data.get("tmux_session_id"),
        resolved_at=datetime.fromisoformat(data["resolved_at"]) if data.get("resolved_at") else None,
        email_thread_id=data.get("email_thread_id")
    )
```

**Step 10: Run test to verify it passes**

Run: `pytest tests/test_state.py::test_permission_request_has_tmux_fields -v`
Expected: PASS

**Step 11: Run all state tests**

Run: `pytest tests/test_state.py -v`
Expected: All PASS

**Step 12: Commit**

```bash
git add src/claude_remote_control/state.py tests/test_state.py
git commit -m "feat: add tmux_session_id fields to Session and PermissionRequest"
```

---

## Task 2: Add tmux_session_id getter to TmuxController

**Files:**
- Modify: `src/claude_remote_control/tmux_controller.py:10-18`
- Test: `tests/test_tmux_controller.py`

**Step 1: Write the failing test**

```python
# tests/test_tmux_controller.py
def test_get_current_session_id():
    """Test getting current tmux session ID."""
    from claude_remote_control.tmux_controller import TmuxController
    import subprocess

    tmux = TmuxController()

    # Mock or test in a real tmux session
    # This test requires running in tmux
    result = tmux.get_current_session_id()

    # If in tmux, should return something like "$35"
    # If not in tmux, should return None
    if 'TMUX' in os.environ:
        assert result is not None
        assert result.startswith('$')
    else:
        assert result is None
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_tmux_controller.py::test_get_current_session_id -v`
Expected: FAIL with "'TmuxController' object has no attribute 'get_current_session_id'"

**Step 3: Implement get_current_session_id method**

```python
# src/claude_remote_control/tmux_controller.py:20-30
def get_current_session_id(self) -> Optional[str]:
    """Get current tmux session id (e.g., $35)."""
    result = subprocess.run(
        ['tmux', 'display-message', '-p', '#{session_id}'],
        capture_output=True,
        text=True
    )
    if result.returncode == 0:
        return result.stdout.strip()
    return None
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_tmux_controller.py::test_get_current_session_id -v`
Expected: PASS

**Step 5: Run all tmux controller tests**

Run: `pytest tests/test_tmux_controller.py -v`
Expected: All PASS

**Step 6: Commit**

```bash
git add src/claude_remote_control/tmux_controller.py tests/test_tmux_controller.py
git commit -m "feat: add get_current_session_id method to TmuxController"
```

---

## Task 3: Update email_parser to use yes/no/always keywords

**Files:**
- Modify: `src/claude_remote_control/email_parser.py:extract_command function`
- Test: `tests/test_email_parser.py`

**Step 1: Write the failing test for yes keyword**

```python
# tests/test_email_parser.py
def test_extract_command_yes():
    """Test that 'yes' keyword is extracted correctly."""
    from claude_remote_control.email_parser import extract_command

    cmd_type, arg = extract_command("yes")
    assert cmd_type == "yes"
    assert arg is None

def test_extract_command_yes_with_context():
    """Test that 'yes' is extracted from a sentence."""
    from claude_remote_control.email_parser import extract_command

    cmd_type, arg = extract_command("Yes, please proceed")
    assert cmd_type == "yes"
    assert arg is None
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_email_parser.py::test_extract_command_yes -v`
Expected: FAIL

**Step 3: Write the failing test for no keyword**

```python
# tests/test_email_parser.py
def test_extract_command_no():
    """Test that 'no' keyword is extracted correctly."""
    from claude_remote_control.email_parser import extract_command

    cmd_type, arg = extract_command("no")
    assert cmd_type == "no"
    assert arg is None
```

**Step 4: Run test to verify it fails**

Run: `pytest tests/test_email_parser.py::test_extract_command_no -v`
Expected: FAIL

**Step 5: Write the failing test for priority**

```python
# tests/test_email_parser.py
def test_extract_command_priority_no_over_yes():
    """Test that 'no' has higher priority than 'yes'."""
    from claude_remote_control.email_parser import extract_command

    cmd_type, arg = extract_command("no yes")
    assert cmd_type == "no"
    assert arg is None
```

**Step 6: Run test to verify it fails**

Run: `pytest tests/test_email_parser.py::test_extract_command_priority_no_over_yes -v`
Expected: FAIL

**Step 7: Implement keyword extraction with priority**

```python
# src/claude_remote_control/email_parser.py
def extract_command(content: str) -> tuple[str, Optional[str]]:
    """Extract command type and argument from cleaned content.

    Priority: no > yes > always > status > custom
    """
    content_lower = content.lower().strip()

    # Priority order: no > yes > always
    if 'no' in content_lower:
        return 'no', None

    if 'yes' in content_lower:
        return 'yes', None

    if 'always' in content_lower:
        return 'always', None

    if content_lower == 'status':
        return 'status', None

    # Everything else is treated as a custom command
    return 'custom', content
```

**Step 8: Run all email parser tests**

Run: `pytest tests/test_email_parser.py -v`
Expected: All PASS (including old tests that now need to use new keywords)

**Step 9: Update old tests that used approve/deny**

Find and update any tests that still use `approve` or `deny` to use `yes` or `no`.

**Step 10: Commit**

```bash
git add src/claude_remote_control/email_parser.py tests/test_email_parser.py
git commit -m "feat: change command keywords from approve/deny to yes/no with priority"
```

---

## Task 4: Add smart option mapping to daemon

**Files:**
- Modify: `src/claude_remote_control/daemon.py`
- Test: `tests/test_daemon.py`

**Step 1: Write the failing test for _find_option_number**

```python
# tests/test_daemon.py
def test_find_option_number():
    """Test finding option number for a keyword."""
    from claude_remote_control.daemon import Daemon

    daemon = Daemon.__new__(Daemon)  # Create instance without __init__

    screen = "Do you want to proceed?\n1. Yes\n2. No\n3. Always"
    assert daemon._find_option_number(screen, "Yes") == '1'
    assert daemon._find_option_number(screen, "No") == '2'
    assert daemon._find_option_number(screen, "Always") == '3'

def test_find_option_number_case_insensitive():
    """Test that keyword matching is case-insensitive."""
    from claude_remote_control.daemon import Daemon

    daemon = Daemon.__new__(Daemon)

    screen = "1. YES\n2. no\n3. Always"
    assert daemon._find_option_number(screen, "yes") == '1'
    assert daemon._find_option_number(screen, "NO") == '2'
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_daemon.py::test_find_option_number -v`
Expected: FAIL

**Step 3: Implement _find_option_number method**

```python
# src/claude_remote_control/daemon.py (add new method)
import re

def _find_option_number(self, screen_content: str, keyword: str) -> Optional[str]:
    """Find the number corresponding to a keyword in screen content.

    Args:
        screen_content: The captured screen content
        keyword: The keyword to search for (e.g., "Yes", "No", "Always")

    Returns:
        The option number as a string (e.g., '1', '2'), or None if not found

    Example:
        screen_content contains "1. Yes" → returns '1'
        screen_content contains "2. No" → returns '2'
    """
    pattern = rf'(\d+)\.\s*{keyword}'
    match = re.search(pattern, screen_content, re.IGNORECASE)
    return match.group(1) if match else None
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_daemon.py::test_find_option_number -v`
Expected: PASS

**Step 5: Replace _handle_approve with _handle_yes**

```python
# src/claude_remote_control/daemon.py
def _handle_yes(self):
    """Handle yes command with smart mapping."""
    # Get pending request
    pending = self.state_manager.list_pending_requests()
    request = pending[0] if pending else None

    if not request:
        logger.warning("No pending request found for yes command")
        return

    # Validate request
    if not request.is_pending():
        logger.warning(f"Request {request.id} is not pending")
        return

    # Get tmux session id
    session = self.state_manager.load_session(request.session_id)
    if not session:
        logger.error(f"Cannot find session for request {request.id}")
        return

    tmux_session_id = session.tmux_session_id
    if not tmux_session_id:
        logger.error(f"No tmux_session_id in session {session.id}, falling back to tmux_session name: {session.tmux_session}")
        tmux_session_id = session.tmux_session

    # Capture screen and find option number
    try:
        screen_content = self.tmux.capture_pane(tmux_session_id, lines=50)
        option_num = self._find_option_number(screen_content, "Yes")

        if not option_num:
            logger.warning(f"Cannot find 'Yes' option in screen")
            return

        logger.info(f"Found 'Yes' at option {option_num}, sending to {tmux_session_id} (name: {session.tmux_session})")

        # Send the number (without Enter)
        self.tmux.send_keys(tmux_session_id, option_num, enter=False)

        request.status = 'approved'
        self.state_manager.save_request(request)
        logger.info(f"Approved request {request.id}")

    except Exception as e:
        logger.error(f"Error handling yes command: {e}")
```

**Step 6: Replace _handle_deny with _handle_no**

```python
# src/claude_remote_control/daemon.py
def _handle_no(self):
    """Handle no command with smart mapping."""
    # Get pending request
    pending = self.state_manager.list_pending_requests()
    request = pending[0] if pending else None

    if not request or not request.is_pending():
        return

    # Get tmux session id
    session = self.state_manager.load_session(request.session_id)
    if not session:
        logger.error(f"Cannot find session for request {request.id}")
        return

    tmux_session_id = session.tmux_session_id
    if not tmux_session_id:
        logger.error(f"No tmux_session_id in session {session.id}, falling back to tmux_session name: {session.tmux_session}")
        tmux_session_id = session.tmux_session

    # Capture screen and find option number
    try:
        screen_content = self.tmux.capture_pane(tmux_session_id, lines=50)
        option_num = self._find_option_number(screen_content, "No")

        if not option_num:
            logger.warning(f"Cannot find 'No' option in screen")
            return

        logger.info(f"Found 'No' at option {option_num}, sending to {tmux_session_id} (name: {session.tmux_session})")

        # Send the number (without Enter)
        self.tmux.send_keys(tmux_session_id, option_num, enter=False)

        request.status = 'denied'
        self.state_manager.save_request(request)
        logger.info(f"Denied request {request.id}")

    except Exception as e:
        logger.error(f"Error handling no command: {e}")
```

**Step 7: Update command routing in _handle_reply**

```python
# src/claude_remote_control/daemon.py (in _handle_reply method)
# Handle command
if cmd_type == 'yes':
    self._handle_yes()
elif cmd_type == 'no':
    self._handle_no()
elif cmd_type == 'always':
    self._handle_always()
elif cmd_type == 'status':
    self._handle_status(reply)
elif cmd_type == 'custom':
    self._handle_custom_command(arg)
```

**Step 8: Remove screen hash checks**

Find and remove any screen hash comparison code in _handle_yes and _handle_no.

**Step 9: Run daemon tests**

Run: `pytest tests/test_daemon.py -v`
Expected: All PASS

**Step 10: Commit**

```bash
git add src/claude_remote_control/daemon.py tests/test_daemon.py
git commit -m "feat: implement smart option mapping for yes/no commands"
```

---

## Task 5: Update hooks to save tmux_session_id

**Files:**
- Modify: `src/claude_remote_control/hooks/session_start.py:61-70`
- Modify: `src/claude_remote_control/hooks/permission_request.py:122-162`

**Step 1: Update session_start.py to save tmux_session_id**

```python
# src/claude_remote_control/hooks/session_start.py:61-70
# Create session
session = Session(
    id=session_id,
    status="active",
    project=project_name,
    branch=branch,
    working_dir=working_dir,
    tmux_session=tmux.get_current_session() or "unknown",
    tmux_session_id=tmux.get_current_session_id(),
    started_at=datetime.now(timezone.utc)
)
```

**Step 2: Update permission_request.py to get and save tmux_session_id**

```python
# src/claude_remote_control/hooks/permission_request.py:122-125
tmux_session = tmux.get_current_session()
tmux_session_id = tmux.get_current_session_id()
logger.info(f"Current tmux session: {tmux_session} (id: {tmux_session_id})")
```

```python
# src/claude_remote_control/hooks/permission_request.py:145-162
# Create request
request = PermissionRequest(
    id=request_id,
    type="permission",
    status="pending",
    session_id=session_id,
    created_at=datetime.now(timezone.utc),
    expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
    screen_hash=screen_hash,
    request={
        "tool": tool,
        "command": args.get("command", ""),
        "description": args.get("description", ""),
        "cwd": os.getcwd()
    },
    tmux_session=tmux_session,  # session name for debug
    tmux_session_id=tmux_session_id  # session id for internal use
)
```

**Step 3: Update email template**

```python
# src/claude_remote_control/hooks/permission_request.py (in email body)
回复 yes 批准
回复 no 拒绝
回复 always 总是批准（添加到白名单）
```

**Step 4: Commit**

```bash
git add src/claude_remote_control/hooks/session_start.py \
        src/claude_remote_control/hooks/permission_request.py
git commit -m "feat: save tmux_session_id in hooks and update email template"
```

---

## Task 6: Update StateManager to find session by UUID

**Files:**
- Modify: `src/claude_remote_control/state.py:load_session method`

**Step 1: Update load_session to search by UUID**

```python
# src/claude_remote_control/state.py
def load_session(self, session_id: str) -> Optional[Session]:
    """Load session from file.

    Args:
        session_id: Can be either "session_xxx" format or UUID format
    """
    path = self.sessions_path / f"{session_id}.json"
    if not path.exists():
        # Try to find session by UUID (Claude's internal session_id)
        for session_file in self.sessions_path.glob("*.json"):
            try:
                with open(session_file) as f:
                    data = json.load(f)
                # Match by id field (which could be UUID or session_xxx format)
                if data.get("id") == session_id:
                    return Session.from_dict(data)
            except Exception:
                continue
        return None
    with open(path) as f:
        data = json.load(f)
    return Session.from_dict(data)
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/state.py
git commit -m "feat: support finding session by UUID in load_session"
```

---

## Task 7: Integration test and rebuild

**Files:**
- Test: Manual testing

**Step 1: Rebuild the package**

Run: `bash rebuild.sh`

**Step 2: Start daemon**

Run: `claude-remote-control start`

**Step 3: Trigger a permission request**

Run any command that requires approval in the tmux session.

**Step 4: Reply to email with "yes"**

Send email reply containing "yes"

**Step 5: Verify logs**

Check daemon.log for:
- "Received command: yes"
- "Found 'Yes' at option X"
- "Sending to $XX"

**Step 6: Test "no" command**

Reply with "no" and verify it works.

**Step 7: Test priority**

Reply with "no yes" and verify only "no" is executed.

**Step 8: Commit final changes**

```bash
git add -A
git commit -m "feat: complete smart option mapping implementation"
```

---

## Summary

This implementation provides:
1. ✅ Dynamic option detection via screen parsing
2. ✅ Keyword-based commands (yes/no/always) with priority
3. ✅ tmux session ID support for reliable targeting
4. ✅ Removed overly strict screen hash checks
5. ✅ Updated email templates

**Total estimated time:** 2-3 hours including testing
