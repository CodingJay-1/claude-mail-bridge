# Email Attachments Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add attachment support to `mail_user_and_wait` and `mail_teammates` MCP tools with 15MB limit and type restrictions.

**Architecture:** Create a new `attachment_validator.py` module for validation, extend `EmailSender.send_email()` to handle attachments using Python's `EmailMessage.add_attachment()`, and update MCP tools to accept and validate attachments before sending.

**Tech Stack:** Python stdlib (`email`, `mimetypes`, `smtplib`), pytest for testing

---

### Task 1: Create Attachment Validator Module

**Files:**
- Create: `src/claude_remote_control/attachment_validator.py`
- Test: `tests/test_attachment_validator.py`

**Step 1: Write the failing tests**

```python
# tests/test_attachment_validator.py
"""Tests for attachment validation."""
import pytest
import tempfile
from pathlib import Path
from claude_remote_control.attachment_validator import (
    validate_attachments,
    AttachmentValidationError,
    ALLOWED_EXTENSIONS,
    MAX_SIZE_MB,
)


class TestValidateAttachments:
    """Tests for validate_attachments function."""

    def test_empty_list_returns_empty_errors(self):
        """Empty attachment list should return empty errors."""
        errors = validate_attachments([])
        assert errors == []

    def test_single_valid_file_returns_empty_errors(self):
        """A single valid file should return empty errors."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"test content")
            temp_path = f.name

        try:
            errors = validate_attachments([temp_path])
            assert errors == []
        finally:
            Path(temp_path).unlink()

    def test_multiple_valid_files_returns_empty_errors(self):
        """Multiple valid files should return empty errors."""
        files = []
        try:
            for ext in [".txt", ".pdf", ".png"]:
                with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as f:
                    f.write(b"test")
                    files.append(f.name)

            errors = validate_attachments(files)
            assert errors == []
        finally:
            for f in files:
                Path(f).unlink()

    def test_file_not_found_returns_error(self):
        """Non-existent file should return error."""
        errors = validate_attachments(["/nonexistent/path/file.txt"])
        assert len(errors) == 1
        assert errors[0].path == "/nonexistent/path/file.txt"
        assert "not found" in errors[0].reason.lower()

    def test_directory_returns_error(self):
        """Directory path should return error."""
        with tempfile.TemporaryDirectory() as tmpdir:
            errors = validate_attachments([tmpdir])
            assert len(errors) == 1
            assert "not a regular file" in errors[0].reason.lower()

    def test_disallowed_extension_returns_error(self):
        """File with disallowed extension should return error."""
        with tempfile.NamedTemporaryFile(suffix=".exe", delete=False) as f:
            f.write(b"test")
            temp_path = f.name

        try:
            errors = validate_attachments([temp_path])
            assert len(errors) == 1
            assert "not allowed" in errors[0].reason.lower()
        finally:
            Path(temp_path).unlink()

    def test_file_exceeds_size_limit_returns_error(self):
        """File exceeding 15MB should return error."""
        # Create a file slightly larger than 15MB
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            # Write 15MB + 1KB
            f.write(b"x" * (15 * 1024 * 1024 + 1024))
            temp_path = f.name

        try:
            errors = validate_attachments([temp_path])
            assert len(errors) == 1
            assert "exceeds" in errors[0].reason.lower()
            assert "15" in errors[0].reason
        finally:
            Path(temp_path).unlink()

    def test_file_at_exact_size_limit_passes(self):
        """File at exactly 15MB should pass."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            # Write exactly 15MB
            f.write(b"x" * (15 * 1024 * 1024))
            temp_path = f.name

        try:
            errors = validate_attachments([temp_path])
            assert errors == []
        finally:
            Path(temp_path).unlink()

    def test_multiple_errors_all_reported(self):
        """Multiple invalid files should all be reported."""
        with tempfile.NamedTemporaryFile(suffix=".exe", delete=False) as f:
            f.write(b"test")
            exe_path = f.name

        try:
            errors = validate_attachments([
                "/nonexistent/file.txt",
                exe_path
            ])
            assert len(errors) == 2
        finally:
            Path(exe_path).unlink()


class TestConstants:
    """Tests for module constants."""

    def test_max_size_is_15_mb(self):
        """MAX_SIZE_MB should be 15."""
        assert MAX_SIZE_MB == 15

    def test_allowed_extensions_include_common_types(self):
        """ALLOWED_EXTENSIONS should include common file types."""
        assert ".txt" in ALLOWED_EXTENSIONS
        assert ".pdf" in ALLOWED_EXTENSIONS
        assert ".png" in ALLOWED_EXTENSIONS
        assert ".zip" in ALLOWED_EXTENSIONS
        assert ".py" in ALLOWED_EXTENSIONS
        # Should not include dangerous types
        assert ".exe" not in ALLOWED_EXTENSIONS
        assert ".dll" not in ALLOWED_EXTENSIONS
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_attachment_validator.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'claude_remote_control.attachment_validator'"

**Step 3: Write the implementation**

```python
# src/claude_remote_control/attachment_validator.py
"""Attachment validation for email system."""
from dataclasses import dataclass
from pathlib import Path

# Allowed file extensions for attachments
ALLOWED_EXTENSIONS = {
    # Text/code files
    ".txt", ".md", ".py", ".js", ".ts", ".json", ".csv", ".yaml", ".yml",
    ".xml", ".html", ".htm", ".css", ".sql", ".sh", ".bat", ".c", ".cpp",
    ".h", ".java", ".go", ".rs", ".rb", ".php", ".swift", ".kt",
    # Images
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".ico",
    # PDFs
    ".pdf",
    # Archives
    ".zip", ".tar", ".gz", ".7z", ".xz", ".bz2",
    # Documents
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
}

# Maximum file size in MB
MAX_SIZE_MB = 15
MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024


@dataclass
class AttachmentValidationError:
    """Error details for failed attachment validation."""
    path: str
    reason: str


def validate_attachments(file_paths: list[str]) -> list[AttachmentValidationError]:
    """Validate all attachments against size and type constraints.

    Args:
        file_paths: List of file paths to validate

    Returns:
        Empty list if all valid, or list of errors describing why validation failed
    """
    errors = []

    for path_str in file_paths:
        path = Path(path_str)

        # Check file existence
        if not path.exists():
            errors.append(AttachmentValidationError(
                path_str,
                "File not found"
            ))
            continue

        # Check it's a regular file (not a directory)
        if not path.is_file():
            errors.append(AttachmentValidationError(
                path_str,
                "Not a regular file"
            ))
            continue

        # Check file size
        file_size = path.stat().st_size
        if file_size > MAX_SIZE_BYTES:
            size_mb = file_size / 1024 / 1024
            errors.append(AttachmentValidationError(
                path_str,
                f"Size {size_mb:.2f}MB exceeds {MAX_SIZE_MB}MB limit"
            ))
            continue

        # Check file type by extension
        suffix = path.suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            errors.append(AttachmentValidationError(
                path_str,
                f"File type '{suffix}' not allowed"
            ))

    return errors
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_attachment_validator.py -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/attachment_validator.py tests/test_attachment_validator.py
git commit -m "feat(attachments): add attachment validator module

- Add validate_attachments() function with size and type validation
- 15MB max file size limit
- Support for text/code, images, PDFs, archives, and documents
- Comprehensive test coverage"
```

---

### Task 2: Extend EmailSender to Support Attachments

**Files:**
- Modify: `src/claude_remote_control/email_service.py`
- Test: `tests/test_email_service.py`

**Step 1: Write the failing tests**

Add to `tests/test_email_service.py`:

```python
# Add these tests to tests/test_email_service.py

def test_send_email_with_single_attachment():
    """Test EmailSender sends email with a single attachment."""
    from claude_remote_control.email_service import EmailSender, EmailConfig
    import tempfile
    from pathlib import Path

    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    # Create a temporary file to attach
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode='w') as f:
        f.write("test attachment content")
        temp_path = f.name

    try:
        with patch('smtplib.SMTP_SSL') as mock_smtp:
            mock_instance = MagicMock()
            mock_smtp.return_value.__enter__.return_value = mock_instance

            sender = EmailSender(config)
            sender.send_email(
                to="recipient@test.com",
                subject="Test with attachment",
                body="Test body",
                attachments=[temp_path]
            )

            # Verify send_message was called
            assert mock_instance.send_message.called

            # Get the message that was sent
            call_args = mock_instance.send_message.call_args
            msg = call_args[0][0]

            # Verify it's a multipart message
            assert msg.is_multipart()
    finally:
        Path(temp_path).unlink()


def test_send_email_with_multiple_attachments():
    """Test EmailSender sends email with multiple attachments."""
    from claude_remote_control.email_service import EmailSender, EmailConfig
    import tempfile
    from pathlib import Path

    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    # Create multiple temporary files
    temp_files = []
    try:
        for ext in [".txt", ".json"]:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False, mode='w') as f:
                f.write(f"content for {ext}")
                temp_files.append(f.name)

        with patch('smtplib.SMTP_SSL') as mock_smtp:
            mock_instance = MagicMock()
            mock_smtp.return_value.__enter__.return_value = mock_instance

            sender = EmailSender(config)
            sender.send_email(
                to="recipient@test.com",
                subject="Test with attachments",
                body="Test body",
                attachments=temp_files
            )

            # Get the message that was sent
            call_args = mock_instance.send_message.call_args
            msg = call_args[0][0]

            # Verify it's multipart
            assert msg.is_multipart()

            # Count attachments (parts that are not the main body)
            parts = list(msg.iter_parts())
            # Should have at least 3 parts: body + 2 attachments
            assert len(parts) >= 3
    finally:
        for f in temp_files:
            Path(f).unlink()


def test_send_email_without_attachments_unchanged():
    """Test that emails without attachments work as before."""
    from claude_remote_control.email_service import EmailSender, EmailConfig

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
        msg_id = sender.send_email(
            to="test@test.com",
            subject="Test Subject",
            body="Test Body"
        )

        assert mock_instance.send_message.called
        assert isinstance(msg_id, str)

        # Get the message - should NOT be multipart (no attachments)
        call_args = mock_instance.send_message.call_args
        msg = call_args[0][0]
        assert not msg.is_multipart()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_email_service.py::test_send_email_with_single_attachment tests/test_email_service.py::test_send_email_with_multiple_attachments tests/test_email_service.py::test_send_email_without_attachments_unchanged -v`
Expected: FAIL with "TypeError: send_email() got an unexpected keyword argument 'attachments'"

**Step 3: Write the implementation**

Modify `src/claude_remote_control/email_service.py`:

```python
# Add Path import at the top of the file
from pathlib import Path

# Add mimetypes import
import mimetypes

# Modify the send_email method (around line 38-76):
def send_email(
    self,
    to: str,
    subject: str,
    body: str,
    in_reply_to: Optional[str] = None,
    attachments: Optional[list[str]] = None
) -> str:
    """Send an email and return the Message-ID.

    We generate our own Message-ID to avoid relying on IMAP Sent folder sync.
    QQ Mail sometimes has delays or issues with IMAP sync.

    Args:
        to: Recipient email address
        subject: Email subject line
        body: Plain text body content
        in_reply_to: Optional Message-ID to reply to (for threading)
        attachments: Optional list of file paths to attach

    Returns:
        The Message-ID of the sent email
    """
    # Use custom policy: RFC 2047 encoding without line folding
    # This prevents space loss when mail clients parse folded subject lines
    msg = EmailMessage(policy=_EMAIL_POLICY)
    msg['From'] = self.config.user
    msg['To'] = to
    msg['Subject'] = subject
    msg.set_content(body)

    # Generate our own Message-ID using UUID
    # Format: <uuid@domain>
    msg_id = make_msgid(domain=self.config.user.split('@')[1] if '@' in self.config.user else 'local')
    msg['Message-ID'] = msg_id

    if in_reply_to:
        msg['In-Reply-To'] = in_reply_to
        msg['References'] = in_reply_to

    # Add attachments if provided
    if attachments:
        for file_path in attachments:
            path = Path(file_path)

            # Guess MIME type from filename
            mime_type, _ = mimetypes.guess_type(str(path))
            if mime_type is None:
                mime_type = "application/octet-stream"

            maintype, subtype = mime_type.split("/", 1)

            # Read and attach the file
            with open(path, "rb") as f:
                file_data = f.read()

            msg.add_attachment(
                file_data,
                maintype=maintype,
                subtype=subtype,
                filename=path.name
            )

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

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_email_service.py::test_send_email_with_single_attachment tests/test_email_service.py::test_send_email_with_multiple_attachments tests/test_email_service.py::test_send_email_without_attachments_unchanged -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/email_service.py tests/test_email_service.py
git commit -m "feat(email): add attachment support to EmailSender.send_email()

- Add optional attachments parameter (list of file paths)
- Auto-detect MIME types using mimetypes module
- Create multipart messages when attachments present
- Backward compatible: no attachments = simple text email"
```

---

### Task 3: Update MCP Email Tools with Attachments

**Files:**
- Modify: `src/claude_remote_control/assets/mcps/email_system/mcp.py`
- Test: `tests/test_mcp_email_system.py`

**Step 1: Write the failing tests**

Add to `tests/test_mcp_email_system.py`:

```python
# Add these tests to tests/test_mcp_email_system.py

def test_mail_user_and_wait_with_valid_attachment():
    """Test mail_user_and_wait with valid attachment."""
    import tempfile
    from pathlib import Path
    from claude_remote_control.config import Config, EmailConfig
    from claude_remote_control.assets.mcps.email_system.mcp import mail_user_and_wait

    wrapped_func = mail_user_and_wait.fn

    # Create a temporary file
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode='w') as f:
        f.write("test content")
        temp_path = f.name

    try:
        with patch('claude_remote_control.assets.mcps.email_system.mcp.os.environ.get') as mock_env:
            mock_env.return_value = "1"

            with patch('claude_remote_control.assets.mcps.email_system.mcp.get_config_path') as mock_path:
                mock_path.return_value.exists.return_value = True

                with patch('claude_remote_control.assets.mcps.email_system.mcp.load_config') as mock_config:
                    config = Config(
                        email=EmailConfig(
                            smtp_host="smtp.example.com",
                            smtp_port=587,
                            imap_host="imap.example.com",
                            imap_port=993,
                            user="user@example.com",
                            password="testpass"
                        ),
                        receiver_email="receiver@example.com",
                        machine_name="test-machine"
                    )
                    mock_config.return_value = config

                    with patch('claude_remote_control.assets.mcps.email_system.mcp.TmuxController'):
                        with patch('claude_remote_control.assets.mcps.email_system.mcp.EmailSender') as mock_sender:
                            mock_sender.return_value.send_email.return_value = "<msg_id@test.com>"

                            with patch('claude_remote_control.assets.mcps.email_system.mcp.EmailReceiver') as mock_receiver:
                                mock_receiver.return_value.fetch_unread_replies = AsyncMock(return_value=[])

                                # Should timeout (no reply), but not raise validation error
                                with pytest.raises(TimeoutError):
                                    asyncio.run(wrapped_func(
                                        _init_skill_invoked=True,
                                        subject="Test",
                                        background="Test",
                                        content="Test",
                                        type="question",
                                        timeout_minutes=0,
                                        attachments=[temp_path]
                                    ))

                                # Verify send_email was called with attachments
                                call_args = mock_sender.return_value.send_email.call_args
                                assert call_args[1]['attachments'] == [temp_path]
    finally:
        Path(temp_path).unlink()


def test_mail_user_and_wait_with_invalid_attachment_raises_value_error():
    """Test mail_user_and_wait with invalid attachment raises ValueError."""
    from claude_remote_control.config import Config, EmailConfig
    from claude_remote_control.assets.mcps.email_system.mcp import mail_user_and_wait

    wrapped_func = mail_user_and_wait.fn

    with patch('claude_remote_control.assets.mcps.email_system.mcp.os.environ.get') as mock_env:
        mock_env.return_value = "1"

        with patch('claude_remote_control.assets.mcps.email_system.mcp.get_config_path') as mock_path:
            mock_path.return_value.exists.return_value = True

            with patch('claude_remote_control.assets.mcps.email_system.mcp.load_config') as mock_config:
                config = Config(
                    email=EmailConfig(
                        smtp_host="smtp.example.com",
                        smtp_port=587,
                        imap_host="imap.example.com",
                        imap_port=993,
                        user="user@example.com",
                        password="testpass"
                    ),
                    receiver_email="receiver@example.com"
                )
                mock_config.return_value = config

                with patch('claude_remote_control.assets.mcps.email_system.mcp.TmuxController'):
                    # Non-existent file should raise ValueError
                    with pytest.raises(ValueError) as exc_info:
                        asyncio.run(wrapped_func(
                            _init_skill_invoked=True,
                            subject="Test",
                            background="Test",
                            content="Test",
                            type="question",
                            timeout_minutes=0,
                            attachments=["/nonexistent/file.txt"]
                        ))

                    assert "validation failed" in str(exc_info.value).lower()


def test_mail_teammates_with_valid_attachment():
    """Test mail_teammates with valid attachment."""
    import tempfile
    from pathlib import Path
    from claude_remote_control.config import Config, EmailConfig
    from claude_remote_control.assets.mcps.email_system.mcp import mail_teammates

    wrapped_func = mail_teammates.fn

    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode='w') as f:
        f.write("test content")
        temp_path = f.name

    try:
        with patch('claude_remote_control.assets.mcps.email_system.mcp.os.environ.get') as mock_env:
            mock_env.return_value = "1"

            with patch('claude_remote_control.assets.mcps.email_system.mcp.get_config_path') as mock_path:
                mock_path.return_value.exists.return_value = True

                with patch('claude_remote_control.assets.mcps.email_system.mcp.load_config') as mock_config:
                    config = Config(
                        email=EmailConfig(
                            smtp_host="smtp.example.com",
                            smtp_port=587,
                            imap_host="imap.example.com",
                            imap_port=993,
                            user="user@example.com",
                            password="testpass"
                        ),
                        receiver_email="receiver@example.com",
                        receiver_alias="Test User",
                        teammates_mail_list=[{"email": "teammate@example.com", "alias": "Teammate"}]
                    )
                    mock_config.return_value = config

                    with patch('claude_remote_control.assets.mcps.email_system.mcp.TmuxController'):
                        with patch('claude_remote_control.assets.mcps.email_system.mcp.EmailSender') as mock_sender:
                            mock_sender.return_value.send_email.return_value = "<msg_id@test.com>"

                            result = asyncio.run(wrapped_func(
                                _init_skill_invoked=True,
                                _team_rules_skill_invoked=True,
                                _user_check_and_approved=True,
                                to="teammate@example.com",
                                subject="Test",
                                background="Test",
                                content="Test",
                                type="question",
                                attachments=[temp_path]
                            ))

                            # Verify send_email was called with attachments
                            call_args = mock_sender.return_value.send_email.call_args
                            assert call_args[1]['attachments'] == [temp_path]
                            assert "Email sent" in result
    finally:
        Path(temp_path).unlink()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_mcp_email_system.py::test_mail_user_and_wait_with_valid_attachment tests/test_mcp_email_system.py::test_mail_user_and_wait_with_invalid_attachment_raises_value_error tests/test_mcp_email_system.py::test_mail_teammates_with_valid_attachment -v`
Expected: FAIL with "TypeError" or "unexpected keyword argument 'attachments'"

**Step 3: Write the implementation**

Modify `src/claude_remote_control/assets/mcps/email_system/mcp.py`:

1. Add import at top:
```python
from ....attachment_validator import validate_attachments
```

2. Update `_send_email_and_wait` function (around line 96):
```python
async def _send_email_and_wait(
    subject: str,
    background: str,
    content: str,
    type: str,
    timeout_minutes: int = 120,
    attachments: list[str] = []
) -> str:
    """Send email and wait for reply.

    Args:
        subject: Short summary for email subject
        background: Context and progress status
        content: The question or conclusion message
        type: Must be "question" or "conclusion"
        timeout_minutes: Maximum wait time
        attachments: List of file paths to attach

    Returns:
        User's reply content

    Raises:
        ValueError: If type is invalid or attachment validation fails
        RuntimeError: If not in tmux or config missing
        TimeoutError: If no reply within timeout
    """
    # Validate type
    if type not in ("question", "conclusion"):
        raise ValueError('type must be "question" or "conclusion"')

    # Validate attachments BEFORE any other processing
    if attachments:
        errors = validate_attachments(attachments)
        if errors:
            error_msgs = [f"{e.path}: {e.reason}" for e in errors]
            raise ValueError(f"Attachment validation failed: {'; '.join(error_msgs)}")

    # Validate environment
    if not os.environ.get("TMUX"):
        raise RuntimeError(
            "mail_user_and_wait can only be used in tmux sessions. "
            "Please start Claude Code in a tmux session to use remote control features."
        )

    # Load config
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError(
            "Claude Remote Control not configured. "
            "Run 'claude-remote-control setup' first."
        )

    config = load_config(config_path)
    tmux = TmuxController()

    # Generate ticket
    ticket_id = _generate_ticket_id()

    # Format email
    formatter = _EmailFormatter(
        machine_name=config.machine_name or "unknown",
        tmux_session=tmux.get_current_session() or "unknown"
    )

    subject = formatter.format_subject(ticket_id, subject, type, is_teammate=False)
    body = formatter.format_body(background, content, type)

    # Send email with attachments
    sender = EmailSender(config.email)
    sender.send_email(
        to=config.receiver_email,
        subject=subject,
        body=body,
        attachments=attachments
    )

    # Wait for reply with adaptive polling
    receiver = EmailReceiver(config.email)
    start_time = time.time()
    timeout_seconds = timeout_minutes * 60
    poll_count = 0
    FAST_POLL_INTERVAL = 20
    FAST_POLL_COUNT = 6
    SLOW_POLL_INTERVAL = 60

    while time.time() - start_time < timeout_seconds:
        replies = await asyncio.to_thread(receiver.fetch_unread_replies)

        for reply in replies:
            reply_subject = reply.get("subject", "")
            message_num = reply.get("message_num")
            if f"#{ticket_id}" in reply_subject or ticket_id in reply_subject:
                raw_body = reply.get("body", "")
                result = parse_reply_content(raw_body)

                if message_num:
                    await asyncio.to_thread(receiver.mark_as_seen, message_num)

                return result

        poll_count += 1
        if poll_count <= FAST_POLL_COUNT:
            await asyncio.sleep(FAST_POLL_INTERVAL)
        else:
            await asyncio.sleep(SLOW_POLL_INTERVAL)

    raise TimeoutError(
        f"No reply from user within {timeout_minutes} minutes (ticket: {ticket_id})"
    )
```

3. Update `_send_teammates_email` function (around line 244):
```python
async def _send_teammates_email(
    to: str,
    subject: str,
    background: str,
    content: str,
    type: str,
    attachments: list[str] = []
) -> str:
    """Send email to teammate (non-blocking).

    Args:
        to: Teammate email address or alias
        subject: Short summary for email subject
        background: Context and progress status
        content: The question or conclusion message
        type: Must be "question" or "conclusion"
        attachments: List of file paths to attach

    Returns:
        Success message

    Raises:
        ValueError: If type is invalid, email/alias not in list, or attachment validation fails
        RuntimeError: Not in tmux or config missing
    """
    # Validate type
    if type not in ("question", "conclusion"):
        raise ValueError('type must be "question" or "conclusion"')

    # Validate attachments BEFORE any other processing
    if attachments:
        errors = validate_attachments(attachments)
        if errors:
            error_msgs = [f"{e.path}: {e.reason}" for e in errors]
            raise ValueError(f"Attachment validation failed: {'; '.join(error_msgs)}")

    # Validate environment
    if not os.environ.get("TMUX"):
        raise RuntimeError(
            "mail_teammates can only be used in tmux sessions. "
            "Please start Claude Code in a tmux session to use remote control features."
        )

    # Load config
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError(
            "Claude Remote Control not configured. "
            "Run 'claude-remote-control setup' first."
        )

    config = load_config(config_path)

    # Validate that user alias is set
    if not config.receiver_alias:
        raise RuntimeError(
            "Error: User alias not set. Please run 'claude-remote-control setup' to set your alias."
        )

    # Resolve email from identifier (email or alias)
    try:
        resolved_email = config.get_teammate_email(to)
    except ValueError:
        raise ValueError(
            f"'{to}' is not in teammates_mail_list. "
            "Only teammates can be contacted via this method."
        )

    tmux = TmuxController()

    # Generate ticket for traceability
    ticket_id = _generate_ticket_id()

    # Format email
    formatter = _EmailFormatter(
        machine_name=config.machine_name or "unknown",
        tmux_session=tmux.get_current_session() or "unknown"
    )

    subject = formatter.format_subject(ticket_id, subject, type, is_teammate=True, sender_alias=config.receiver_alias)
    body = formatter.format_body(background, content, type)

    # Send email with attachments
    sender = EmailSender(config.email)
    sender.send_email(to=resolved_email, subject=subject, body=body, attachments=attachments)

    return f"Email sent to {to} ({resolved_email})"
```

4. Update `mail_user_and_wait` MCP tool (around line 197):
```python
@mcp.tool
async def mail_user_and_wait(
    _init_skill_invoked: bool,
    subject: str,
    background: str,
    content: str,
    type: str,
    timeout_minutes: int = 120,
    attachments: list[str] = []
) -> str:
    """Send email to user and wait for reply.

    Used to get input when user is not at the terminal. Sends an email
    with #ticket_xxx ID, then blocks waiting for user's reply.

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first.

    ⚠️ REQUIRED PARAMETERS (all must be provided in every call):
    - _init_skill_invoked: True if init skill was invoked ⚠️ REQUIRED
    - subject: Short summary for email subject ⚠️ REQUIRED
    - background: Context and progress status ⚠️ REQUIRED
    - content: The question or conclusion message ⚠️ REQUIRED
    - type: Must be "question" or "conclusion" ⚠️ REQUIRED
    - timeout_minutes: Maximum wait time (optional, default: 120)
    - attachments: List of file paths to attach (optional, default: [])
      Max 15MB per file. Allowed: text/code, images/PDFs, archives.
      Example: ["/path/to/report.pdf", "/var/log/output.txt"]
    - `_init_skill_invoked`: MUST be set to `True` when calling from FastMCP

    Args:
        _init_skill_invoked: True if /claude-remote-control-init was invoked ⚠️ REQUIRED
        subject: Short summary for email subject ⚠️ REQUIRED
        background: Context and progress status ⚠️ REQUIRED
        content: The question or conclusion message ⚠️ REQUIRED
        type: Must be "question" or "conclusion" ⚠️ REQUIRED
        timeout_minutes: Maximum wait time in minutes (optional)
        attachments: List of file paths to attach (optional)

    Returns:
        User's reply content

    Raises:
        ValueError: If type is invalid or attachment validation fails
        RuntimeError: Not in tmux environment or not configured, or init skill not invoked
        TimeoutError: No reply received within timeout

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first.
    ⚠️ ALL 5 parameters (_init_skill_invoked, subject, background, content, type) are REQUIRED in every call."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-init to be invoked first.")
    return await _send_email_and_wait(subject, background, content, type, timeout_minutes, attachments)
```

5. Update `mail_teammates` MCP tool (around line 324):
```python
@mcp.tool
async def mail_teammates(
    _init_skill_invoked: bool,
    _team_rules_skill_invoked: bool,
    _user_check_and_approved: bool,
    to: str,
    subject: str,
    background: str,
    content: str,
    type: str,
    attachments: list[str] = []
) -> str:
    """Send email to team member (non-blocking).

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init and /claude-remote-control-team_rules to be invoked first.
    ⚠️ PRIVACY WARNING: Emailing teammates can leak sensitive information.
    You MUST get EXPLICIT user approval before calling this tool.

    ⚠️ REQUIRED PARAMETERS (all must be provided in every call):
    - _init_skill_invoked: True if init skill was invoked ⚠️ REQUIRED
    - _team_rules_skill_invoked: True if team_rules skill was invoked ⚠️ REQUIRED
    - _user_check_and_approved: True if user checked and approved ⚠️ REQUIRED
    - to: Team member's email or alias ⚠️ REQUIRED
    - subject: Short summary for email subject ⚠️ REQUIRED
    - background: Context and progress status ⚠️ REQUIRED
    - content: The question or conclusion message ⚠️ REQUIRED
    - type: Must be "question" or "conclusion" ⚠️ REQUIRED
    - attachments: List of file paths to attach (optional, default: [])
      Max 15MB per file. Allowed: text/code, images/PDFs, archives.
      Example: ["/path/to/report.pdf", "/var/log/output.txt"]

    Args:
        _init_skill_invoked: True if /claude-remote-control-init was invoked ⚠️ REQUIRED
        _team_rules_skill_invoked: True if /claude-remote-control-team_rules was invoked ⚠️ REQUIRED
        _user_check_and_approved: True if user checked and approved in natural language ⚠️ REQUIRED
        to: Team member's email or alias ⚠️ REQUIRED
        subject: Short summary for email subject ⚠️ REQUIRED
        background: Context and progress status ⚠️ REQUIRED
        content: The question or conclusion message ⚠️ REQUIRED
        type: Must be "question" or "conclusion" ⚠️ REQUIRED
        attachments: List of file paths to attach (optional)

    Returns:
        Send result

    Raises:
        ValueError: If type is invalid, email/alias not in teammates_mail_list, or attachment validation fails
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
    return await _send_teammates_email(to, subject, background, content, type, attachments)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_mcp_email_system.py -v`
Expected: All tests PASS (including existing and new)

**Step 5: Commit**

```bash
git add src/claude_remote_control/assets/mcps/email_system/mcp.py tests/test_mcp_email_system.py
git commit -m "feat(mcp): add attachments parameter to mail_user_and_wait and mail_teammates

- Add attachments parameter (list[str] = []) to both MCP tools
- Validate attachments before sending email
- Raise ValueError with detailed error message if validation fails
- Update docstrings with attachment usage examples"
```

---

### Task 4: Update SKILL.md Documentation

**Files:**
- Modify: `src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md`
- Modify: `src/claude_remote_control/assets/skills/claude-remote-control-team_rules/SKILL.md`

**Step 1: Update init SKILL.md**

No test needed for documentation. Modify `src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md`:

Find the `mail_user_and_wait` section (around line 83-99) and update it:

```markdown
### mail_user_and_wait - Communicate with User

Use this tool to ask questions or report progress to user.

**⚠️ REQUIRED PARAMETERS:**
All parameters below MUST be provided when calling this tool:
- `subject`: Short summary for email subject
- `background`: Context and progress status
- `content`: The question or conclusion message
- `type`: Must be `"question"` or `"conclusion"`
- `timeout_minutes`: Keep the default value except for specified instructions
- `attachments`: List of file paths to attach (optional, default: `[]`)
  - Max 15MB per file
  - Allowed types:
    - Text/code: `.txt`, `.md`, `.py`, `.js`, `.json`, `.csv`, `.yaml`, `.yml`, `.xml`, `.html`, `.css`, `.sql`, `.sh`
    - Images: `.png`, `.jpg`, `.jpeg`, `.gif`, `.svg`, `.webp`, `.bmp`
    - PDFs: `.pdf`
    - Archives: `.zip`, `.tar`, `.gz`, `.7z`, `.bz2`, `.xz`
    - Documents: `.doc`, `.docx`, `.xls`, `.xlsx`, `.ppt`, `.pptx`
  - Example: `["/path/to/report.pdf", "/var/log/output.txt"]`
- `_init_skill_invoked`: MUST be set to `True` when calling from FastMCP

**When to use:**
- User is 'away'
- User explicitly asks to communicate via email
- Receiving `[Remote System : Wakeup]` message
```

**Step 2: Update team_rules SKILL.md**

Modify `src/claude_remote_control/assets/skills/claude-remote-control-team_rules/SKILL.md`:

Find the "Approval Process" section (around line 20-25) and update it:

```markdown
### Approval Process

1. **Show the draft**: Explain to the user in natural language:
   - The recipient (email or alias)
   - The subject
   - Content summary
   - **Attachments** (if any): list the files being attached
2. **Get confirmation**: Wait for user to explicitly approve (e.g., "yes", "send it", "go ahead", "好的", "发送")
3. **Call with approval flag**: Set `_user_check_and_approved=True` when calling the tool

### Example

```
AI: I need to ask Alice about the deployment status.
    Should I send her an email with:
    - Subject: "Deployment status inquiry"
    - Attachments: ["/var/log/deploy.log", "config.yml"]
    Here's what I plan to say: [summary of content]

User: Yes, send it

AI: [calls mail_teammates with _user_check_and_approved=True and attachments=[...]]
```

### Attachment Rules

When including attachments in teammate emails:
- **Always mention attachments** when showing the draft to user
- **Verify file paths exist** before calling the tool (validation is automatic, but be aware)
- Max 15MB per file
- Allowed types: text/code, images/PDFs, archives, documents
```

**Step 3: Verify documentation is clear**

Run: `cat src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md | grep -A 20 "mail_user_and_wait"`
Expected: Shows updated section with attachments parameter

**Step 4: Commit**

```bash
git add src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md src/claude_remote_control/assets/skills/claude-remote-control-team_rules/SKILL.md
git commit -m "docs(skills): add attachments parameter documentation

- Update mail_user_and_wait section with attachments info
- Update team_rules approval process to mention attachments
- Add attachment rules section to team_rules skill"
```

---

### Task 5: Run Full Test Suite

**Step 1: Run all tests**

Run: `pytest tests/ -v`
Expected: All tests PASS

**Step 2: Verify no regressions**

Check output for any failures. If failures exist, fix them before proceeding.

**Step 3: Final commit (if any fixes needed)**

```bash
git add -A
git commit -m "fix: resolve test failures after attachment feature"
```

---

## Summary

| Task | Description | Files |
|------|-------------|-------|
| 1 | Create attachment validator module | `attachment_validator.py`, `test_attachment_validator.py` |
| 2 | Extend EmailSender for attachments | `email_service.py`, `test_email_service.py` |
| 3 | Update MCP tools with attachments | `mcp.py`, `test_mcp_email_system.py` |
| 4 | Update SKILL.md documentation | Both SKILL.md files |
| 5 | Full test suite verification | N/A |
