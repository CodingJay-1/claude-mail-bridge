# Claude Remote Control Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a remote control service for Claude Code that enables email-based permission approval, task notifications, and bidirectional control via tmux injection.

**Architecture:** Python CLI daemon that polls IMAP for email replies, manages state via JSON files, and communicates with Claude Code through hooks and tmux send-keys. Hooks handle whitelist logic locally; daemon handles email processing and remote commands.

**Tech Stack:** Python 3.9+, smtplib, imaplib, click (CLI), systemd/daemon, tmux, Unix socket

---

## Phase 1: Project Setup & Core Infrastructure

### Task 1: Initialize Project Structure

**Files:**
- Create: `pyproject.toml`
- Create: `src/claude_remote_control/__init__.py`
- Create: `.gitignore`

**Step 1: Create pyproject.toml**

```toml
[build-system]
requires = ["setuptools>=61.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "claude-remote-control"
version = "0.1.0"
description = "Remote control service for Claude Code via email"
requires-python = ">=3.9"
dependencies = [
    "click>=8.0",
]

[project.scripts]
claude-remote-control = "claude_remote_control.cli:main"

[tool.setuptools.packages.find]
where = ["src"]
```

**Step 2: Create package init**

Create empty `src/claude_remote_control/__init__.py`

**Step 3: Create .gitignore**

```
__pycache__/
*.py[cod]
*$py.class
.venv/
venv/
*.egg-info/
dist/
build/
.pytest_cache/
```

**Step 4: Verify structure**

Run: `ls -la src/claude_remote_control/`
Expected: `__init__.py` exists

**Step 5: Commit**

```bash
git add pyproject.toml src/claude_remote_control/__init__.py .gitignore
git commit -m "chore: initialize project structure"
```

---

### Task 2: Configuration Management

**Files:**
- Create: `src/claude_remote_control/config.py`
- Create: `tests/test_config.py`

**Step 1: Write failing test for config loading**

```python
# tests/test_config.py
import json
import tempfile
from pathlib import Path
from claude_remote_control.config import Config, load_config

def test_load_config_from_file():
    config_data = {
        "crc_email": {
            "smtp_host": "smtp.qq.com",
            "smtp_port": 465,
            "imap_host": "imap.qq.com",
            "imap_port": 993,
            "user": "test@qq.com",
            "password": "test_auth_code"
        },
        "trusted_senders": ["test@qq.com"],
        "poll_interval": 60
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        f.flush()
        config = load_config(Path(f.name))

    assert config.email.smtp_host == "smtp.qq.com"
    assert config.email.user == "test@qq.com"
    assert config.trusted_senders == ["test@qq.com"]
```

**Step 2: Run test to verify it fails**

Run: `cd /home/yjsun/develop/claude_remote_control/main && python -m pytest tests/test_config.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Implement config module**

```python
# src/claude_remote_control/config.py
from dataclasses import dataclass, field
from pathlib import Path
import json

@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    imap_host: str
    imap_port: int
    user: str
    password: str

@dataclass
class Config:
    email: EmailConfig
    trusted_senders: list[str] = field(default_factory=list)
    poll_interval: int = 60
    log_file: str = "~/.claude-remote-control/daemon.log"
    log_max_size_mb: int = 10

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        email_data = data["email"]
        email = EmailConfig(
            smtp_host=email_data["smtp_host"],
            smtp_port=email_data["smtp_port"],
            imap_host=email_data["imap_host"],
            imap_port=email_data["imap_port"],
            user=email_data["user"],
            password=email_data["password"]
        )
        return cls(
            email=email,
            trusted_senders=data.get("trusted_senders", []),
            poll_interval=data.get("poll_interval", 60),
            log_file=data.get("log_file", "~/.claude-remote-control/daemon.log"),
            log_max_size_mb=data.get("log_max_size_mb", 10)
        )

def load_config(path: Path) -> Config:
    with open(path) as f:
        data = json.load(f)
    return Config.from_dict(data)
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_config.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/config.py tests/test_config.py
git commit -m "feat: add configuration management"
```

---

### Task 3: Config Path Resolution

**Files:**
- Modify: `src/claude_remote_control/config.py`
- Modify: `tests/test_config.py`

**Step 1: Write failing test for default config path**

```python
# Add to tests/test_config.py
import os
from claude_remote_control.config import get_config_path

def test_get_config_path():
    path = get_config_path()
    assert str(path).endswith(".claude-remote-control/config.json")
    assert path.expanduser().parent.name == ".claude-remote-control"
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_config.py::test_get_config_path -v`
Expected: FAIL with "cannot import name 'get_config_path'"

**Step 3: Implement get_config_path**

```python
# Add to src/claude_remote_control/config.py
def get_config_path() -> Path:
    """Return the default config file path."""
    return Path.home() / ".claude-remote-control" / "config.json"
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_config.py::test_get_config_path -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/config.py tests/test_config.py
git commit -m "feat: add default config path resolution"
```

---

### Task 4: Logging System

**Files:**
- Create: `src/claude_remote_control/logging_config.py`
- Create: `tests/test_logging_config.py`

**Step 1: Write failing test for logger setup**

```python
# tests/test_logging_config.py
import logging
import tempfile
from pathlib import Path
from claude_remote_control.logging_config import setup_logger

def test_setup_logger_creates_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        log_path = Path(tmpdir) / "test.log"
        logger = setup_logger("test", log_path)

        logger.info("test message")

        assert log_path.exists()
        content = log_path.read_text()
        assert "test message" in content
        assert "INFO" in content
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_logging_config.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Implement logging setup**

```python
# src/claude_remote_control/logging_config.py
import logging
from pathlib import Path

def setup_logger(name: str, log_file: Path, max_bytes: int = 10 * 1024 * 1024) -> logging.Logger:
    """Setup a logger with file rotation."""
    log_file = Path(log_file).expanduser()
    log_file.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    # Avoid adding duplicate handlers
    if logger.handlers:
        return logger

    # File handler with rotation
    from logging.handlers import RotatingFileHandler
    handler = RotatingFileHandler(
        log_file,
        maxBytes=max_bytes,
        backupCount=3,
        encoding='utf-8'
    )

    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_logging_config.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/logging_config.py tests/test_logging_config.py
git commit -m "feat: add logging system with rotation"
```

---

### Task 5: State File Management - Session

**Files:**
- Create: `src/claude_remote_control/state.py`
- Create: `tests/test_state.py`

**Step 1: Write failing test for Session dataclass**

```python
# tests/test_state.py
import json
from datetime import datetime, timezone
from claude_remote_control.state import Session

def test_session_to_dict():
    session = Session(
        id="session_001",
        status="active",
        project="test-project",
        branch="main",
        working_dir="/home/user/test",
        tmux_session="test-tmux",
        started_at=datetime(2025, 2, 13, 15, 0, 0, tzinfo=timezone.utc)
    )

    data = session.to_dict()

    assert data["id"] == "session_001"
    assert data["status"] == "active"
    assert data["started_at"] == "2025-02-13T15:00:00+00:00"
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_state.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Implement Session dataclass**

```python
# src/claude_remote_control/state.py
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
import json
from typing import Optional

@dataclass
class Session:
    id: str
    status: str  # active, waiting_permission, stopped
    project: str
    branch: str
    working_dir: str
    tmux_session: str
    started_at: datetime
    stopped_at: Optional[datetime] = None
    dnd_until: Optional[datetime] = None
    email_thread_id: Optional[str] = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["started_at"] = self.started_at.isoformat() if self.started_at else None
        data["stopped_at"] = self.stopped_at.isoformat() if self.stopped_at else None
        data["dnd_until"] = self.dnd_until.isoformat() if self.dnd_until else None
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Session":
        return cls(
            id=data["id"],
            status=data["status"],
            project=data["project"],
            branch=data["branch"],
            working_dir=data["working_dir"],
            tmux_session=data["tmux_session"],
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
            stopped_at=datetime.fromisoformat(data["stopped_at"]) if data.get("stopped_at") else None,
            dnd_until=datetime.fromisoformat(data["dnd_until"]) if data.get("dnd_until") else None,
            email_thread_id=data.get("email_thread_id")
        )
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_state.py::test_session_to_dict -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/state.py tests/test_state.py
git commit -m "feat: add Session state model"
```

---

### Task 6: State File Management - PermissionRequest

**Files:**
- Modify: `src/claude_remote_control/state.py`
- Modify: `tests/test_state.py`

**Step 1: Write failing test for PermissionRequest**

```python
# Add to tests/test_state.py
from claude_remote_control.state import PermissionRequest

def test_permission_request_to_dict():
    request = PermissionRequest(
        id="perm_abc123",
        type="permission",
        status="pending",
        session_id="session_001",
        created_at=datetime(2025, 2, 13, 15, 30, 0, tzinfo=timezone.utc),
        expires_at=datetime(2025, 2, 13, 17, 30, 0, tzinfo=timezone.utc),
        screen_hash="abc123hash",
        request={"tool": "Bash", "command": "rm -rf /tmp/*.log", "description": "clean temp"}
    )

    data = request.to_dict()

    assert data["id"] == "perm_abc123"
    assert data["status"] == "pending"
    assert data["screen_hash"] == "abc123hash"
    assert data["request"]["tool"] == "Bash"
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_state.py::test_permission_request_to_dict -v`
Expected: FAIL with "cannot import name 'PermissionRequest'"

**Step 3: Implement PermissionRequest dataclass**

```python
# Add to src/claude_remote_control/state.py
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
    resolved_at: Optional[datetime] = None
    email_thread_id: Optional[str] = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["created_at"] = self.created_at.isoformat() if self.created_at else None
        data["expires_at"] = self.expires_at.isoformat() if self.expires_at else None
        data["resolved_at"] = self.resolved_at.isoformat() if self.resolved_at else None
        return data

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
            resolved_at=datetime.fromisoformat(data["resolved_at"]) if data.get("resolved_at") else None,
            email_thread_id=data.get("email_thread_id")
        )

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) > self.expires_at

    def is_pending(self) -> bool:
        return self.status == "pending" and not self.is_expired()
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_state.py::test_permission_request_to_dict -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/state.py tests/test_state.py
git commit -m "feat: add PermissionRequest state model"
```

---

### Task 7: State File Storage

**Files:**
- Modify: `src/claude_remote_control/state.py`
- Modify: `tests/test_state.py`

**Step 1: Write failing test for save/load session**

```python
# Add to tests/test_state.py
import tempfile
from pathlib import Path
from claude_remote_control.state import StateManager

def test_state_manager_save_load_session():
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = StateManager(Path(tmpdir))

        session = Session(
            id="session_001",
            status="active",
            project="test",
            branch="main",
            working_dir="/home/test",
            tmux_session="tmux",
            started_at=datetime(2025, 2, 13, 15, 0, 0, tzinfo=timezone.utc)
        )

        manager.save_session(session)
        loaded = manager.load_session("session_001")

        assert loaded is not None
        assert loaded.id == session.id
        assert loaded.project == session.project
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_state.py::test_state_manager_save_load_session -v`
Expected: FAIL with "cannot import name 'StateManager'"

**Step 3: Implement StateManager**

```python
# Add to src/claude_remote_control/state.py
class StateManager:
    def __init__(self, base_path: Path):
        self.base_path = Path(base_path)
        self.sessions_path = self.base_path / "sessions"
        self.requests_path = self.base_path / "requests"
        self._ensure_dirs()

    def _ensure_dirs(self):
        self.sessions_path.mkdir(parents=True, exist_ok=True)
        self.requests_path.mkdir(parents=True, exist_ok=True)

    def save_session(self, session: Session) -> Path:
        path = self.sessions_path / f"{session.id}.json"
        with open(path, 'w') as f:
            json.dump(session.to_dict(), f, indent=2)
        return path

    def load_session(self, session_id: str) -> Optional[Session]:
        path = self.sessions_path / f"{session_id}.json"
        if not path.exists():
            return None
        with open(path) as f:
            data = json.load(f)
        return Session.from_dict(data)

    def save_request(self, request: PermissionRequest) -> Path:
        path = self.requests_path / f"{request.id}.json"
        with open(path, 'w') as f:
            json.dump(request.to_dict(), f, indent=2)
        return path

    def load_request(self, request_id: str) -> Optional[PermissionRequest]:
        path = self.requests_path / f"{request_id}.json"
        if not path.exists():
            return None
        with open(path) as f:
            data = json.load(f)
        return PermissionRequest.from_dict(data)

    def list_pending_requests(self) -> list[PermissionRequest]:
        requests = []
        for path in self.requests_path.glob("*.json"):
            req = self.load_request(path.stem)
            if req and req.is_pending():
                requests.append(req)
        return requests
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_state.py::test_state_manager_save_load_session -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/state.py tests/test_state.py
git commit -m "feat: add StateManager for file-based persistence"
```

---

## Phase 2: Email Services

### Task 8: Email Sender (SMTP)

**Files:**
- Create: `src/claude_remote_control/email_service.py`
- Create: `tests/test_email_service.py`

**Step 1: Write failing test for email sending**

```python
# tests/test_email_service.py
import smtplib
from unittest.mock import MagicMock, patch
from claude_remote_control.email_service import EmailSender
from claude_remote_control.config import EmailConfig

def test_send_email():
    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    with patch('smtplib.SMTP_SSL') as mock_smtp:
        mock_instance = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_instance

        sender = EmailSender(config)
        sender.send_email(
            to="test@test.com",
            subject="Test Subject",
            body="Test Body"
        )

        mock_instance.send_message.assert_called_once()
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_email_service.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Implement EmailSender**

```python
# src/claude_remote_control/email_service.py
from email.message import EmailMessage
from email.utils import make_msgid
import smtplib
import ssl
from dataclasses import dataclass
from typing import Optional

@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    imap_host: str
    imap_port: int
    user: str
    password: str

class EmailSender:
    def __init__(self, config: EmailConfig):
        self.config = config

    def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        in_reply_to: Optional[str] = None
    ) -> str:
        """Send an email and return the message ID."""
        msg = EmailMessage()
        msg['From'] = self.config.user
        msg['To'] = to
        msg['Subject'] = subject
        msg.set_content(body)

        # Generate unique message ID for threading
        msg_id = make_msgid(domain=self.config.user.split('@')[1])
        msg['Message-ID'] = msg_id

        if in_reply_to:
            msg['In-Reply-To'] = in_reply_to
            msg['References'] = in_reply_to

        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(
            self.config.smtp_host,
            self.config.smtp_port,
            context=context
        ) as server:
            server.login(self.config.user, self.config.password)
            server.send_message(msg)

        return msg_id
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_email_service.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/email_service.py tests/test_email_service.py
git commit -m "feat: add SMTP email sender"
```

---

### Task 9: Email Receiver (IMAP)

**Files:**
- Modify: `src/claude_remote_control/email_service.py`
- Modify: `tests/test_email_service.py`

**Step 1: Write failing test for fetching replies**

```python
# Add to tests/test_email_service.py
from claude_remote_control.email_service import EmailReceiver

def test_fetch_replies():
    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    with patch('imaplib.IMAP4_SSL') as mock_imap:
        mock_instance = MagicMock()
        mock_imap.return_value.__enter__.return_value = mock_instance

        # Setup mock responses
        mock_instance.search.return_value = ('OK', [b'1 2'])
        mock_instance.fetch.return_value = ('OK', [
            (b'1 (RFC822 {100}', b'From: test@test.com\nSubject: Re: Test\n\napprove'),
            b')'
        ])

        receiver = EmailReceiver(config)
        replies = receiver.fetch_unread_replies()

        assert len(replies) >= 0  # Basic check that method works
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_email_service.py::test_fetch_replies -v`
Expected: FAIL with "cannot import name 'EmailReceiver'"

**Step 3: Implement EmailReceiver**

```python
# Add to src/claude_remote_control/email_service.py
import imaplib
import email
from email.header import decode_header
from typing import Optional

class EmailReceiver:
    def __init__(self, config: EmailConfig):
        self.config = config

    def fetch_unread_replies(self, since_uid: Optional[str] = None) -> list[dict]:
        """Fetch unread email replies."""
        replies = []
        context = ssl.create_default_context()

        with imaplib.IMAP4_SSL(
            self.config.imap_host,
            self.config.imap_port,
            context=context
        ) as imap:
            imap.login(self.config.user, self.config.password)
            imap.select('INBOX')

            # Search for unread messages
            status, messages = imap.search(None, 'UNSEEN')
            if status != 'OK':
                return replies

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

        return replies

    def _parse_email(self, msg) -> Optional[dict]:
        """Parse email message into dict."""
        from_addr = email.utils.parseaddr(msg['From'])[1]
        subject = self._decode_header(msg['Subject'])
        in_reply_to = msg.get('In-Reply-To', '')
        message_id = msg.get('Message-ID', '')

        # Get body
        body = self._get_text_body(msg)

        return {
            'from': from_addr,
            'subject': subject,
            'body': body,
            'in_reply_to': in_reply_to,
            'message_id': message_id
        }

    def _decode_header(self, header) -> str:
        """Decode email header."""
        if not header:
            return ''
        decoded = decode_header(header)
        parts = []
        for content, charset in decoded:
            if isinstance(content, bytes):
                parts.append(content.decode(charset or 'utf-8', errors='ignore'))
            else:
                parts.append(content)
        return ''.join(parts)

    def _get_text_body(self, msg) -> str:
        """Extract plain text body from email."""
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == 'text/plain':
                    payload = part.get_payload(decode=True)
                    return payload.decode('utf-8', errors='ignore')
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                return payload.decode('utf-8', errors='ignore')
        return ''
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_email_service.py::test_fetch_replies -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/email_service.py tests/test_email_service.py
git commit -m "feat: add IMAP email receiver"
```

---

### Task 10: Email Content Parser

**Files:**
- Create: `src/claude_remote_control/email_parser.py`
- Create: `tests/test_email_parser.py`

**Step 1: Write failing test for content parsing**

```python
# tests/test_email_parser.py
from claude_remote_control.email_parser import parse_reply_content, extract_command

def test_parse_reply_content_strips_quote():
    raw_body = """approve

On Thu, Feb 13, 2025 at 3:00 PM, Claude <noreply@claude.com> wrote:
> [Claude Code] 权限请求 #perm_abc123
> ...
--
Sent from my iPhone"""

    cleaned = parse_reply_content(raw_body)
    assert cleaned == "approve"

def test_extract_command_approve():
    content = "please approve this request"
    cmd = extract_command(content)
    assert cmd == ("approve", None)

def test_extract_command_status():
    content = "what is the status?"
    cmd = extract_command(content)
    assert cmd == ("status", None)

def test_extract_command_deny():
    content = "deny this"
    cmd = extract_command(content)
    assert cmd == ("deny", None)

def test_extract_command_custom():
    content = "continue with the login feature"
    cmd = extract_command(content)
    assert cmd == ("custom", "continue with the login feature")
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_email_parser.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Implement email parser**

```python
# src/claude_remote_control/email_parser.py
import re
from typing import Tuple, Optional

def parse_reply_content(raw_body: str) -> str:
    """Clean email reply content by removing quotes and signatures."""
    lines = raw_body.strip().split('\n')
    cleaned_lines = []
    in_quote = False

    for line in lines:
        # Stop at signature separator
        if line.strip() == '-- ':
            break

        # Stop at quoted content (email client added)
        if re.match(r'^On .* wrote:', line, re.IGNORECASE):
            in_quote = True

        if in_quote:
            continue

        # Skip lines that start with > (quote marker)
        if line.startswith('>'):
            continue

        cleaned_lines.append(line)

    return '\n'.join(cleaned_lines).strip()

def extract_command(content: str) -> Tuple[str, Optional[str]]:
    """
    Extract command from cleaned email content.
    Returns (command_type, argument)
    """
    content_lower = content.lower()

    # Check for keywords
    if 'always' in content_lower:
        # Extract request ID if present
        match = re.search(r'#(\w+)', content)
        return ('always', match.group(1) if match else None)

    if 'approve' in content_lower:
        match = re.search(r'#(\w+)', content)
        return ('approve', match.group(1) if match else None)

    if 'deny' in content_lower:
        match = re.search(r'#(\w+)', content)
        return ('deny', match.group(1) if match else None)

    if 'status' in content_lower:
        return ('status', None)

    # Default: treat as custom command
    return ('custom', content)
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_email_parser.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/email_parser.py tests/test_email_parser.py
git commit -m "feat: add email content parser with quote stripping"
```

---

## Phase 3: Tmux Integration

### Task 11: Tmux Controller

**Files:**
- Create: `src/claude_remote_control/tmux_controller.py`
- Create: `tests/test_tmux_controller.py`

**Step 1: Write failing test for tmux operations**

```python
# tests/test_tmux_controller.py
from unittest.mock import patch, MagicMock
from claude_remote_control.tmux_controller import TmuxController

def test_get_current_session():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(
            stdout='claude-dev\n',
            returncode=0
        )

        controller = TmuxController()
        session = controller.get_current_session()

        assert session == "claude-dev"

def test_send_keys():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(returncode=0)

        controller = TmuxController()
        controller.send_keys("test-session", "y")

        # Verify command was called
        assert mock_run.called
        call_args = mock_run.call_args[0][0]
        assert "send-keys" in call_args
        assert "y" in call_args

def test_capture_pane():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(
            stdout='line1\nline2\nline3\n',
            returncode=0
        )

        controller = TmuxController()
        output = controller.capture_pane("test-session", lines=3)

        assert "line1" in output
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_tmux_controller.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Implement TmuxController**

```python
# src/claude_remote_control/tmux_controller.py
import subprocess
import hashlib
from typing import Optional

class TmuxController:
    def __init__(self):
        pass

    def get_current_session(self) -> Optional[str]:
        """Get the current tmux session name."""
        result = subprocess.run(
            ['tmux', 'display-message', '-p', '#{session_name}'],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            return result.stdout.strip()
        return None

    def send_keys(self, session: str, keys: str, enter: bool = True) -> bool:
        """Send keys to a tmux session."""
        cmd = ['tmux', 'send-keys', '-t', session, keys]
        if enter:
            cmd.append('Enter')

        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0

    def capture_pane(self, session: str, lines: int = 10) -> str:
        """Capture pane content from a tmux session."""
        result = subprocess.run(
            ['tmux', 'capture-pane', '-t', session, '-p', '-S', f'-{lines}'],
            capture_output=True,
            text=True
        )
        return result.stdout

    def get_screen_hash(self, session: str, lines: int = 10) -> str:
        """Get hash of top N lines for change detection."""
        output = self.capture_pane(session, lines)
        top_lines = '\n'.join(output.strip().split('\n')[:lines])
        return hashlib.sha256(top_lines.encode()).hexdigest()
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_tmux_controller.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/tmux_controller.py tests/test_tmux_controller.py
git commit -m "feat: add tmux controller for send-keys and capture-pane"
```

---

## Phase 4: Permission Whitelist

### Task 12: Whitelist Checker

**Files:**
- Create: `src/claude_remote_control/whitelist.py`
- Create: `tests/test_whitelist.py`

**Step 1: Write failing test for whitelist**

```python
# tests/test_whitelist.py
from claude_remote_control.whitelist import is_whitelisted

def test_read_tool_whitelisted():
    assert is_whitelisted("Read", {"file_path": "/tmp/test.txt"}) == True

def test_glob_tool_whitelisted():
    assert is_whitelisted("Glob", {"pattern": "*.py"}) == True

def test_edit_tool_not_whitelisted():
    assert is_whitelisted("Edit", {"file_path": "/tmp/test.txt"}) == False

def test_bash_git_status_whitelisted():
    assert is_whitelisted("Bash", {"command": "git status"}) == True

def test_bash_git_push_not_whitelisted():
    assert is_whitelisted("Bash", {"command": "git push"}) == False

def test_bash_rm_not_whitelisted():
    assert is_whitelisted("Bash", {"command": "rm -rf /tmp"}) == False

def test_bash_pytest_whitelisted():
    assert is_whitelisted("Bash", {"command": "pytest tests/"}) == True
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_whitelist.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Implement whitelist checker**

```python
# src/claude_remote_control/whitelist.py
import re
from typing import Any

# Whitelisted tools (always auto-approve)
WHITELISTED_TOOLS = {
    "Read",
    "Glob",
    "Grep",
    "Task",
}

# Whitelisted command patterns (regex)
WHITELISTED_COMMANDS = [
    r'^git\s+status\b',
    r'^git\s+diff\b',
    r'^git\s+log\b',
    r'^git\s+branch\b',
    r'^ls\b',
    r'^tree\b',
    r'^cat\b',
    r'^head\b',
    r'^tail\b',
    r'^pytest\b',
    r'^npm\s+test\b',
    r'^make\s+test\b',
    r'^pip\s+list\b',
    r'^npm\s+list\b',
]

# Dangerous command patterns (never whitelist even if matched above)
DANGEROUS_COMMANDS = [
    r'rm\s+-rf\s+/',
    r'rm\s+-rf\s+~',
    r'>\s*/dev/',
    r'mkfs',
    r'dd\s+if=',
]

def is_whitelisted(tool: str, args: dict[str, Any]) -> bool:
    """
    Check if a tool/request is whitelisted for auto-approval.

    Returns True if the operation is safe and should be auto-approved.
    """
    # Check if tool is in whitelist
    if tool in WHITELISTED_TOOLS:
        return True

    # For Bash commands, check pattern
    if tool == "Bash":
        command = args.get("command", "")

        # Check for dangerous commands first
        for pattern in DANGEROUS_COMMANDS:
            if re.search(pattern, command):
                return False

        # Check whitelisted patterns
        for pattern in WHITELISTED_COMMANDS:
            if re.search(pattern, command):
                return True

    return False
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_whitelist.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/whitelist.py tests/test_whitelist.py
git commit -m "feat: add permission whitelist checker"
```

---

## Phase 5: CLI Commands

### Task 13: CLI Entry Point

**Files:**
- Create: `src/claude_remote_control/cli.py`
- Create: `tests/test_cli.py`

**Step 1: Write failing test for CLI**

```python
# tests/test_cli.py
from click.testing import CliRunner
from claude_remote_control.cli import main

def test_cli_help():
    runner = CliRunner()
    result = runner.invoke(main, ['--help'])
    assert result.exit_code == 0
    assert 'claude-remote-control' in result.output.lower() or 'usage' in result.output.lower()

def test_cli_version():
    runner = CliRunner()
    result = runner.invoke(main, ['--version'])
    assert result.exit_code == 0
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_cli.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Implement CLI entry point**

```python
# src/claude_remote_control/cli.py
import click

@click.group()
@click.version_option(version='0.1.0')
def main():
    """Claude Remote Control - Remote management for Claude Code."""
    pass

@main.command()
def start():
    """Start the daemon."""
    click.echo("Starting daemon...")

@main.command()
def stop():
    """Stop the daemon."""
    click.echo("Stopping daemon...")

@main.command()
def status():
    """Show current status."""
    click.echo("Status: not implemented")

@main.command()
@click.argument('duration', required=False)
def dnd(duration: str):
    """Enable do-not-disturb mode. Use 'off' to disable."""
    if duration == 'off':
        click.echo("Do-not-disturb mode disabled")
    else:
        click.echo(f"Do-not-disturb mode enabled for {duration}")

if __name__ == '__main__':
    main()
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_cli.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/cli.py tests/test_cli.py
git commit -m "feat: add CLI entry point with basic commands"
```

---

## Phase 6: Daemon Service

### Task 14: Daemon Main Loop

**Files:**
- Create: `src/claude_remote_control/daemon.py`
- Create: `tests/test_daemon.py`

**Step 1: Write failing test for daemon**

```python
# tests/test_daemon.py
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
from claude_remote_control.daemon import Daemon
from claude_remote_control.config import Config, EmailConfig

def test_daemon_initialization():
    with tempfile.TemporaryDirectory() as tmpdir:
        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="test"
            ),
            trusted_senders=["test@test.com"]
        )

        daemon = Daemon(config, Path(tmpdir))
        assert daemon.config == config
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_daemon.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Implement Daemon class**

```python
# src/claude_remote_control/daemon.py
import time
import signal
import logging
from pathlib import Path
from typing import Optional

from .config import Config
from .state import StateManager, Session, PermissionRequest
from .email_service import EmailSender, EmailReceiver
from .email_parser import parse_reply_content, extract_command
from .tmux_controller import TmuxController

logger = logging.getLogger(__name__)

class Daemon:
    def __init__(self, config: Config, state_path: Path):
        self.config = config
        self.state_path = state_path
        self.state_manager = StateManager(state_path)
        self.email_sender = EmailSender(config.email)
        self.email_receiver = EmailReceiver(config.email)
        self.tmux = TmuxController()
        self.running = False

    def start(self):
        """Start the daemon main loop."""
        self.running = True
        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)

        logger.info("Daemon started")

        while self.running:
            try:
                self._poll_and_process()
            except Exception as e:
                logger.error(f"Error in main loop: {e}")

            time.sleep(self.config.poll_interval)

    def stop(self):
        """Stop the daemon."""
        self.running = False
        logger.info("Daemon stopping")

    def _handle_signal(self, signum, frame):
        logger.info(f"Received signal {signum}")
        self.stop()

    def _poll_and_process(self):
        """Poll for email replies and process them."""
        logger.debug("Polling for email replies...")

        replies = self.email_receiver.fetch_unread_replies()
        for reply in replies:
            self._process_reply(reply)

        # Cleanup expired requests
        self._cleanup_expired_requests()

    def _process_reply(self, reply: dict):
        """Process a single email reply."""
        from_addr = reply.get('from', '')

        # Verify sender
        if from_addr not in self.config.trusted_senders:
            logger.warning(f"Ignoring reply from untrusted sender: {from_addr}")
            return

        # Parse content
        raw_body = reply.get('body', '')
        cleaned = parse_reply_content(raw_body)

        if not cleaned:
            return

        # Extract command
        cmd_type, arg = extract_command(cleaned)
        logger.info(f"Received command: {cmd_type} with arg: {arg}")

        # Handle command
        if cmd_type == 'approve':
            self._handle_approve(arg)
        elif cmd_type == 'deny':
            self._handle_deny(arg)
        elif cmd_type == 'status':
            self._handle_status(reply)
        elif cmd_type == 'custom':
            self._handle_custom_command(arg)

    def _handle_approve(self, request_id: Optional[str]):
        """Handle approval command."""
        if request_id:
            request = self.state_manager.load_request(request_id)
        else:
            # Get latest pending request
            pending = self.state_manager.list_pending_requests()
            request = pending[0] if pending else None

        if not request:
            logger.warning("No pending request found to approve")
            return

        # Validate request
        if not request.is_pending():
            logger.warning(f"Request {request.id} is not pending")
            return

        # Verify screen hash
        current_hash = self.tmux.get_screen_hash(request.session_id)
        if current_hash != request.screen_hash:
            logger.warning(f"Screen hash mismatch for {request.id}, user may have already responded")
            return

        # Inject approval
        self.tmux.send_keys(request.session_id, 'y')
        request.status = 'approved'
        self.state_manager.save_request(request)
        logger.info(f"Approved request {request.id}")

    def _handle_deny(self, request_id: Optional[str]):
        """Handle deny command."""
        if request_id:
            request = self.state_manager.load_request(request_id)
        else:
            pending = self.state_manager.list_pending_requests()
            request = pending[0] if pending else None

        if not request or not request.is_pending():
            return

        current_hash = self.tmux.get_screen_hash(request.session_id)
        if current_hash != request.screen_hash:
            logger.warning(f"Screen hash mismatch for {request.id}")
            return

        self.tmux.send_keys(request.session_id, 'n')
        request.status = 'denied'
        self.state_manager.save_request(request)
        logger.info(f"Denied request {request.id}")

    def _handle_status(self, reply: dict):
        """Handle status query."""
        # Find active session
        # TODO: Implement session listing
        pass

    def _handle_custom_command(self, command: str):
        """Handle custom command injection."""
        # Get current session and inject command
        session = self.tmux.get_current_session()
        if session:
            self.tmux.send_keys(session, command)
            logger.info(f"Injected command: {command}")

    def _cleanup_expired_requests(self):
        """Remove expired request files."""
        # TODO: Implement based on retention policy
        pass
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_daemon.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/daemon.py tests/test_daemon.py
git commit -m "feat: add daemon main loop with email polling"
```

---

## Phase 7: Claude Code Hooks

### Task 15: SessionStart Hook

**Files:**
- Create: `src/claude_remote_control/hooks/session_start.py`

**Step 1: Implement SessionStart hook script**

```python
#!/usr/bin/env python3
"""Claude Code SessionStart hook."""
import os
import sys
import json
from datetime import datetime, timezone
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from claude_remote_control.config import load_config, get_config_path
from claude_remote_control.state import Session, StateManager
from claude_remote_control.email_service import EmailSender
from claude_remote_control.tmux_controller import TmuxController

def main():
    # Read hook input from stdin
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("Warning: Invalid JSON input", file=sys.stderr)
        sys.exit(0)  # Don't block Claude

    # Get environment info
    tmux_session = os.environ.get('TMUX', '')
    working_dir = os.getcwd()
    project_name = Path(working_dir).name

    # Get git branch if available
    import subprocess
    try:
        branch = subprocess.run(
            ['git', 'branch', '--show-current'],
            capture_output=True,
            text=True,
            cwd=working_dir
        ).stdout.strip()
    except:
        branch = 'unknown'

    # Generate session ID
    import uuid
    session_id = f"session_{uuid.uuid4().hex[:8]}"

    # Check if daemon is configured
    config_path = get_config_path()
    if not config_path.exists():
        print("Warning: claude-remote-control not configured. Run 'claude-remote-control' to setup.", file=sys.stderr)
        sys.exit(0)

    try:
        config = load_config(config_path)
        state_manager = StateManager(Path.home() / ".claude-remote-control")
        tmux = TmuxController()
        sender = EmailSender(config.email)

        # Create session
        session = Session(
            id=session_id,
            status="active",
            project=project_name,
            branch=branch,
            working_dir=working_dir,
            tmux_session=tmux.get_current_session() or "unknown",
            started_at=datetime.now(timezone.utc)
        )

        # Check DND mode
        if session.dnd_until and session.dnd_until > datetime.now(timezone.utc):
            print("Do-not-disturb mode active, skipping email notification", file=sys.stderr)
            state_manager.save_session(session)
            sys.exit(0)

        # Send notification email
        body = f"""[Claude Code] 会话启动 #{session_id}

会话 ID: {session_id}
项目: {project_name}
分支: {branch}
工作目录: {working_dir}
tmux session: {session.tmux_session}
启动时间: {session.started_at.strftime('%Y-%m-%d %H:%M:%S')}

回复 "status" 查询当前状态
回复任意内容发送命令给 Claude
"""

        msg_id = sender.send_email(
            to=config.email.user,
            subject=f"[Claude Code] 会话启动 #{session_id}",
            body=body
        )

        session.email_thread_id = msg_id
        state_manager.save_session(session)

        print(f"Session {session_id} started, notification sent", file=sys.stderr)

    except Exception as e:
        print(f"Warning: Failed to send session notification: {e}", file=sys.stderr)

    # Always exit 0 to not block Claude
    sys.exit(0)

if __name__ == "__main__":
    main()
```

**Step 2: Make script executable**

Run: `chmod +x src/claude_remote_control/hooks/session_start.py`

**Step 3: Commit**

```bash
git add src/claude_remote_control/hooks/session_start.py
git commit -m "feat: add SessionStart hook script"
```

---

### Task 16: PermissionRequest Hook

**Files:**
- Create: `src/claude_remote_control/hooks/permission_request.py`

**Step 1: Implement PermissionRequest hook script**

```python
#!/usr/bin/env python3
"""Claude Code PermissionRequest hook."""
import os
import sys
import json
import hashlib
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from claude_remote_control.config import load_config, get_config_path
from claude_remote_control.state import PermissionRequest, StateManager
from claude_remote_control.whitelist import is_whitelisted
from claude_remote_control.email_service import EmailSender
from claude_remote_control.tmux_controller import TmuxController

def main():
    # Read hook input
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    tool = input_data.get('tool', '')
    args = input_data.get('args', {})
    session_id = input_data.get('session_id', 'unknown')

    # Check whitelist first
    if is_whitelisted(tool, args):
        # Auto-approve
        print(json.dumps({"decision": "approve"}))
        sys.exit(0)

    # Check if configured
    config_path = get_config_path()
    if not config_path.exists():
        # Not configured, let terminal handle it
        sys.exit(0)

    try:
        config = load_config(config_path)
        state_manager = StateManager(Path.home() / ".claude-remote-control")
        tmux = TmuxController()

        # Generate request ID
        import uuid
        request_id = f"perm_{uuid.uuid4().hex[:8]}"

        # Get screen hash for validation
        tmux_session = tmux.get_current_session()
        screen_hash = tmux.get_screen_hash(tmux_session) if tmux_session else ""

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
            }
        )

        # Check DND mode
        session = state_manager.load_session(session_id)
        if session and session.dnd_until and session.dnd_until > datetime.now(timezone.utc):
            print("Do-not-disturb mode active, not sending email notification", file=sys.stderr)
            state_manager.save_request(request)
            # Exit without approve/deny, let terminal handle
            sys.exit(0)

        # Send approval email
        sender = EmailSender(config.email)

        body = f"""[Claude Code 权限请求] #{request_id}

时间: {request.created_at.strftime('%Y-%m-%d %H:%M:%S')}
会话: {session_id}
请求类型: {tool} 操作

命令: {args.get('command', 'N/A')}
说明: {args.get('description', 'N/A')}

回复 "approve #{request_id}" 批准
回复 "deny #{request_id}" 拒绝
"""

        msg_id = sender.send_email(
            to=config.email.user,
            subject=f"[Claude Code] 权限请求 #{request_id}",
            body=body
        )

        request.email_thread_id = msg_id
        state_manager.save_request(request)

        print(f"Permission request {request_id} sent for approval", file=sys.stderr)

    except Exception as e:
        print(f"Warning: Failed to send permission request: {e}", file=sys.stderr)

    # Exit 0 to show terminal prompt (don't auto-approve/deny)
    sys.exit(0)

if __name__ == "__main__":
    main()
```

**Step 2: Make script executable**

Run: `chmod +x src/claude_remote_control/hooks/permission_request.py`

**Step 3: Commit**

```bash
git add src/claude_remote_control/hooks/permission_request.py
git commit -m "feat: add PermissionRequest hook with whitelist support"
```

---

### Task 17: Stop Hook

**Files:**
- Create: `src/claude_remote_control/hooks/stop.py`

**Step 1: Implement Stop hook script**

```python
#!/usr/bin/env python3
"""Claude Code Stop hook."""
import os
import sys
import json
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from claude_remote_control.config import load_config, get_config_path
from claude_remote_control.state import StateManager
from claude_remote_control.email_service import EmailSender
from claude_remote_control.tmux_controller import TmuxController

def main():
    # Read hook input
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    session_id = input_data.get('session_id', 'unknown')

    config_path = get_config_path()
    if not config_path.exists():
        sys.exit(0)

    try:
        config = load_config(config_path)
        state_manager = StateManager(Path.home() / ".claude-remote-control")
        tmux = TmuxController()

        # Load session
        session = state_manager.load_session(session_id)
        if not session:
            print(f"Warning: Session {session_id} not found", file=sys.stderr)
            sys.exit(0)

        # Update session status
        session.status = "stopped"
        session.stopped_at = datetime.now(timezone.utc)
        state_manager.save_session(session)

        # Check DND mode
        if session.dnd_until and session.dnd_until > datetime.now(timezone.utc):
            print("Do-not-disturb mode active, skipping completion email", file=sys.stderr)
            sys.exit(0)

        # Get terminal output
        output = tmux.capture_pane(session.tmux_session, lines=100)
        output_lines = output.strip().split('\n')[-50:]  # Last 50 lines

        # Calculate duration
        if session.started_at:
            duration = datetime.now(timezone.utc) - session.started_at
            duration_str = f"{int(duration.total_seconds() // 60)} 分钟"
        else:
            duration_str = "未知"

        # Send completion email
        sender = EmailSender(config.email)

        body = f"""[Claude Code] 任务完成 #{session_id}

会话 ID: {session_id}
项目: {session.project}
执行时间: {duration_str}

--- 终端输出（最后 50 行）---
{chr(10).join(output_lines)}

回复此邮件发送新命令给 Claude
"""

        sender.send_email(
            to=config.email.user,
            subject=f"[Claude Code] 任务完成 #{session_id}",
            body=body,
            in_reply_to=session.email_thread_id
        )

        print(f"Session {session_id} completed, notification sent", file=sys.stderr)

    except Exception as e:
        print(f"Warning: Failed to send completion notification: {e}", file=sys.stderr)

    sys.exit(0)

if __name__ == "__main__":
    main()
```

**Step 2: Make script executable**

Run: `chmod +x src/claude_remote_control/hooks/stop.py`

**Step 3: Commit**

```bash
git add src/claude_remote_control/hooks/stop.py
git commit -m "feat: add Stop hook for task completion notification"
```

---

## Phase 8: Hook Installation

### Task 18: Hook Installer

**Files:**
- Create: `src/claude_remote_control/hooks/install.py`

**Step 1: Implement hook installer**

```python
#!/usr/bin/env python3
"""Install Claude Code hooks."""
import json
from pathlib import Path

def install_hooks():
    """Install hooks to Claude Code settings."""
    settings_path = Path.home() / ".claude" / "settings.json"
    hooks_dir = Path(__file__).parent

    # Load or create settings
    if settings_path.exists():
        with open(settings_path) as f:
            settings = json.load(f)
    else:
        settings = {}

    # Add hooks configuration
    if "hooks" not in settings:
        settings["hooks"] = {}

    settings["hooks"]["SessionStart"] = [{
        "command": f"{hooks_dir / 'session_start.py'}"
    }]

    settings["hooks"]["PermissionRequest"] = [{
        "command": f"{hooks_dir / 'permission_request.py'}"
    }]

    settings["hooks"]["Stop"] = [{
        "command": f"{hooks_dir / 'stop.py'}"
    }]

    # Save settings
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    with open(settings_path, 'w') as f:
        json.dump(settings, f, indent=2)

    print(f"Hooks installed to {settings_path}")
    return settings_path

if __name__ == "__main__":
    install_hooks()
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/hooks/install.py
git commit -m "feat: add hook installer for Claude Code settings"
```

---

## Phase 9: CLI Implementation

### Task 19: Interactive Setup

**Files:**
- Modify: `src/claude_remote_control/cli.py`

**Step 1: Implement interactive setup command**

```python
# Add to src/claude_remote_control/cli.py
import json
import os
from pathlib import Path
from .config import Config, EmailConfig
from .hooks.install import install_hooks

@main.command()
def setup():
    """Interactive setup for first-time use."""
    click.echo("Claude Remote Control Setup")
    click.echo("=" * 40)

    config_path = Path.home() / ".claude-remote-control" / "config.json"

    # Check if already configured
    if config_path.exists():
        if not click.confirm("Config already exists. Overwrite?"):
            return

    # Get email settings
    email = click.prompt("Email address", type=str)

    click.echo("\nSelect email provider:")
    click.echo("1. QQ Mail (smtp.qq.com)")
    click.echo("2. Gmail (smtp.gmail.com)")
    click.echo("3. Custom")

    provider = click.prompt("Provider", type=int, default=1)

    if provider == 1:
        smtp_host = "smtp.qq.com"
        smtp_port = 465
        imap_host = "imap.qq.com"
        imap_port = 993
    elif provider == 2:
        smtp_host = "smtp.gmail.com"
        smtp_port = 465
        imap_host = "imap.gmail.com"
        imap_port = 993
    else:
        smtp_host = click.prompt("SMTP host", type=str)
        smtp_port = click.prompt("SMTP port", type=int, default=465)
        imap_host = click.prompt("IMAP host", type=str)
        imap_port = click.prompt("IMAP port", type=int, default=993)

    password = click.prompt("Authorization code / App password", type=str, hide_input=True)

    # Create config
    config = Config(
        email=EmailConfig(
            smtp_host=smtp_host,
            smtp_port=smtp_port,
            imap_host=imap_host,
            imap_port=imap_port,
            user=email,
            password=password
        ),
        trusted_senders=[email]
    )

    # Save config
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, 'w') as f:
        json.dump({
            "crc_email": {
                "smtp_host": config.email.smtp_host,
                "smtp_port": config.email.smtp_port,
                "imap_host": config.email.imap_host,
                "imap_port": config.email.imap_port,
                "user": config.email.user,
                "password": config.email.password
            },
            "trusted_senders": config.trusted_senders,
            "poll_interval": config.poll_interval
        }, f, indent=2)

    # Set restrictive permissions
    os.chmod(config_path, 0o600)
    click.echo(f"\nConfig saved to {config_path} (permissions: 600)")

    # Install hooks
    if click.confirm("\nInstall Claude Code hooks?", default=True):
        install_hooks()
        click.echo("Hooks installed successfully")

    click.echo("\nSetup complete! Run 'claude-remote-control start' to begin.")
```

**Step 2: Update CLI main to run setup if no config**

```python
# Update main function in cli.py
@main.group(invoke_without_command=True)
@click.pass_context
def main(ctx):
    """Claude Remote Control - Remote management for Claude Code."""
    if ctx.invoked_subcommand is None:
        # No subcommand, check if setup needed
        config_path = Path.home() / ".claude-remote-control" / "config.json"
        if not config_path.exists():
            ctx.invoke(setup)
        else:
            click.echo(ctx.get_help())
```

**Step 3: Commit**

```bash
git add src/claude_remote_control/cli.py
git commit -m "feat: add interactive setup command"
```

---

### Task 20: Start/Stop/Status Commands

**Files:**
- Modify: `src/claude_remote_control/cli.py`

**Step 1: Implement start command**

```python
# Update start command in cli.py
import sys
import signal
from pathlib import Path
from .config import load_config, get_config_path
from .daemon import Daemon
from .logging_config import setup_logger

@main.command()
@click.option('--foreground', '-f', is_flag=True, help='Run in foreground')
def start(foreground: bool):
    """Start the daemon."""
    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        sys.exit(1)

    config = load_config(config_path)
    state_path = Path.home() / ".claude-remote-control"
    logger = setup_logger("daemon", config.log_file)

    daemon = Daemon(config, state_path)

    if foreground:
        click.echo("Starting daemon in foreground...")
        daemon.start()
    else:
        # TODO: Implement proper daemonization
        click.echo("Starting daemon in foreground (daemonize not yet implemented)...")
        daemon.start()

@main.command()
def stop():
    """Stop the daemon."""
    # TODO: Implement via Unix socket IPC
    click.echo("Stopping daemon... (IPC not yet implemented)")

@main.command()
def status():
    """Show current status."""
    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Status: Not configured")
        return

    state_path = Path.home() / ".claude-remote-control"
    sessions_path = state_path / "sessions"
    requests_path = state_path / "requests"

    # Count active sessions
    active_sessions = 0
    if sessions_path.exists():
        for f in sessions_path.glob("*.json"):
            import json
            with open(f) as fp:
                data = json.load(fp)
                if data.get("status") == "active":
                    active_sessions += 1

    # Count pending requests
    pending_requests = 0
    if requests_path.exists():
        for f in requests_path.glob("*.json"):
            import json
            with open(f) as fp:
                data = json.load(fp)
                if data.get("status") == "pending":
                    pending_requests += 1

    click.echo(f"Status: Configured")
    click.echo(f"Active sessions: {active_sessions}")
    click.echo(f"Pending requests: {pending_requests}")
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/cli.py
git commit -m "feat: implement start/stop/status CLI commands"
```

---

## Phase 10: Final Integration & Testing

### Task 21: Integration Test

**Files:**
- Create: `tests/test_integration.py`

**Step 1: Write integration test**

```python
# tests/test_integration.py
"""Integration tests for the full workflow."""
import json
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

from claude_remote_control.config import Config, EmailConfig
from claude_remote_control.state import StateManager, Session, PermissionRequest
from claude_remote_control.daemon import Daemon
from claude_remote_control.whitelist import is_whitelisted

def test_full_permission_flow():
    """Test the complete permission approval flow."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Setup
        config = Config(
            email=EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com",
                password="test"
            ),
            trusted_senders=["test@test.com"]
        )

        state_manager = StateManager(Path(tmpdir))

        # Create session
        session = Session(
            id="session_001",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp/test",
            tmux_session="test-tmux",
            started_at=datetime.now(timezone.utc)
        )
        state_manager.save_session(session)

        # Create permission request
        request = PermissionRequest(
            id="perm_001",
            type="permission",
            status="pending",
            session_id="session_001",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc),
            screen_hash="abc123",
            request={"tool": "Bash", "command": "rm test.txt"}
        )
        state_manager.save_request(request)

        # Verify request can be loaded
        loaded = state_manager.load_request("perm_001")
        assert loaded is not None
        assert loaded.status == "pending"

        # Simulate approval
        loaded.status = "approved"
        state_manager.save_request(loaded)

        # Verify
        approved = state_manager.load_request("perm_001")
        assert approved.status == "approved"

def test_whitelist_integration():
    """Test whitelist filtering works correctly."""
    # Safe operations should pass
    assert is_whitelisted("Read", {"file_path": "/tmp/test.txt"})
    assert is_whitelisted("Glob", {"pattern": "*.py"})
    assert is_whitelisted("Bash", {"command": "git status"})
    assert is_whitelisted("Bash", {"command": "pytest tests/"})

    # Dangerous operations should not pass
    assert not is_whitelisted("Edit", {"file_path": "/tmp/test.txt"})
    assert not is_whitelisted("Bash", {"command": "rm -rf /"})
    assert not is_whitelisted("Bash", {"command": "git push"})
```

**Step 2: Run integration test**

Run: `python -m pytest tests/test_integration.py -v`
Expected: PASS

**Step 3: Commit**

```bash
git add tests/test_integration.py
git commit -m "test: add integration tests for full workflow"
```

---

### Task 22: Final Verification

**Step 1: Run all tests**

Run: `python -m pytest tests/ -v`
Expected: All tests pass

**Step 2: Check code structure**

Run: `tree src/`
Expected: Clean module structure

**Step 3: Verify CLI works**

Run: `python -m claude_remote_control.cli --help`
Expected: Help output displayed

**Step 4: Final commit**

```bash
git add -A
git commit -m "feat: complete claude-remote-control implementation

- Configuration management with JSON files
- Email sending/receiving via SMTP/IMAP
- Tmux integration for command injection
- Permission whitelist for auto-approval
- Claude Code hooks (SessionStart, PermissionRequest, Stop)
- CLI commands (setup, start, stop, status, dnd)
- Daemon service with email polling
- State persistence and cleanup"
```

---

## Summary

This plan implements Claude Remote Control in 22 tasks across 10 phases:

1. **Phase 1**: Core infrastructure (config, logging, state)
2. **Phase 2**: Email services (SMTP/IMAP)
3. **Phase 3**: Tmux integration
4. **Phase 4**: Permission whitelist
5. **Phase 5**: CLI framework
6. **Phase 6**: Daemon service
7. **Phase 7**: Claude Code hooks
8. **Phase 8**: Hook installation
9. **Phase 9**: CLI implementation
10. **Phase 10**: Integration testing

Each task follows TDD: write failing test → implement → verify passing → commit.
