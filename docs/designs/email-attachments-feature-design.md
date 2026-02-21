# Email Attachments Feature Design

## Overview

Add attachment support to `mail_user_and_wait` and `mail_teammates` MCP tools, allowing AI to send files (logs, reports, screenshots, code, etc.) to users and teammates.

## Requirements

- **Direction**: Send only (no receiving attachments from users/teammates)
- **Max file size**: 15MB per file
- **Allowed file types**:
  - Text/code: `.txt`, `.md`, `.py`, `.js`, `.json`, `.csv`, `.yaml`, `.yml`, `.xml`, `.html`, `.css`, `.sql`, `.sh`, `.bat`
  - Images: `.png`, `.jpg`, `.jpeg`, `.gif`, `.svg`, `.webp`, `.bmp`
  - PDFs: `.pdf`
  - Archives: `.zip`, `.tar`, `.gz`, `.7z`, `.tar.gz`, `.tar.bz2`, `.xz`
- **Multiple attachments**: Support sending multiple files in one email
- **Error handling**: Fail entire email if any attachment is invalid

## API Changes

### MCP Tool Parameters

Add optional `attachments` parameter to both tools:

```python
async def mail_user_and_wait(
    _init_skill_invoked: bool,
    subject: str,
    background: str,
    content: str,
    type: str,
    timeout_minutes: int = 120,
    attachments: list[str] = []  # NEW: default empty list
) -> str:
```

```python
async def mail_teammates(
    _init_skill_invoked: bool,
    _team_rules_skill_invoked: bool,
    _user_check_and_approved: bool,
    to: str,
    subject: str,
    background: str,
    content: str,
    type: str,
    attachments: list[str] = []  # NEW: default empty list
) -> str:
```

Usage example:
```python
mail_user_and_wait(
    _init_skill_invoked=True,
    subject="Report attached",
    background="Task completed",
    content="Here is the analysis report",
    type="conclusion",
    attachments=["/var/log/output.txt", "/home/user/report.pdf"]
)
```

## Implementation

### 1. New File: `src/claude_remote_control/attachment_validator.py`

```python
from dataclasses import dataclass
from pathlib import Path

ALLOWED_EXTENSIONS = {
    # Text/code
    ".txt", ".md", ".py", ".js", ".json", ".csv", ".yaml", ".yml",
    ".xml", ".html", ".css", ".sql", ".sh", ".bat",
    # Images
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp",
    # PDFs
    ".pdf",
    # Archives
    ".zip", ".tar", ".gz", ".7z", ".tar.gz", ".tar.bz2", ".xz",
}

MAX_SIZE_MB = 15
MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024


@dataclass
class AttachmentValidationError:
    """Error details for failed attachment validation."""
    path: str
    reason: str  # e.g., "File not found", "Size exceeds limit", "Unsupported file type"


def validate_attachments(file_paths: list[str]) -> list[AttachmentValidationError]:
    """Validate all attachments against size and type constraints.

    Args:
        file_paths: List of file paths to validate

    Returns:
        Empty list if all valid, or list of errors
    """
    errors = []

    for path_str in file_paths:
        path = Path(path_str)

        # Check file existence
        if not path.exists():
            errors.append(AttachmentValidationError(path_str, "File not found"))
            continue

        if not path.is_file():
            errors.append(AttachmentValidationError(path_str, "Not a regular file"))
            continue

        # Check file size
        file_size = path.stat().st_size
        if file_size > MAX_SIZE_BYTES:
            errors.append(AttachmentValidationError(
                path_str,
                f"Size {file_size / 1024 / 1024:.2f}MB exceeds {MAX_SIZE_MB}MB limit"
            ))
            continue

        # Check file type
        if path.suffix.lower() not in ALLOWED_EXTENSIONS:
            errors.append(AttachmentValidationError(
                path_str,
                f"File type {path.suffix} not allowed"
            ))

    return errors
```

### 2. Modify: `src/claude_remote_control/email_service.py`

Extend `EmailSender.send_email()` method:

```python
from email.message import EmailMessage
from mimetypes import guess_type
# ... existing imports ...

class EmailSender:
    """Sends emails via SMTP and retrieves actual Message-ID from IMAP."""

    def __init__(self, config: EmailConfig):
        self.config = config

    def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        in_reply_to: Optional[str] = None,
        attachments: Optional[list[str]] = None  # NEW
    ) -> str:
        """Send an email and return the Message-ID.

        Args:
            to: Recipient email address
            subject: Email subject
            body: Email body content
            in_reply_to: Optional Message-ID for threading
            attachments: Optional list of file paths to attach

        Returns:
            Message-ID of sent email
        """
        msg = EmailMessage(policy=_EMAIL_POLICY)
        msg['From'] = self.config.user
        msg['To'] = to
        msg['Subject'] = subject

        # Set body content
        msg.set_content(body)

        # Add attachments if provided
        if attachments:
            for file_path in attachments:
                path = Path(file_path)
                mime_type, _ = guess_type(file_path)
                if mime_type is None:
                    mime_type = "application/octet-stream"

                maintype, subtype = mime_type.split("/", 1)

                with open(path, "rb") as f:
                    msg.add_attachment(
                        f.read(),
                        maintype=maintype,
                        subtype=subtype,
                        filename=path.name
                    )

        # Generate Message-ID
        msg_id = make_msgid(domain=self.config.user.split('@')[1] if '@' in self.config.user else 'local')
        msg['Message-ID'] = msg_id

        if in_reply_to:
            msg['In-Reply-To'] = in_reply_to
            msg['References'] = in_reply_to

        # Send via SMTP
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

### 3. Modify: `src/claude_remote_control/assets/mcps/email_system/mcp.py`

Update internal functions and MCP tool signatures:

```python
from ....attachment_validator import validate_attachments
# ... existing imports ...

async def _send_email_and_wait(
    subject: str,
    background: str,
    content: str,
    type: str,
    timeout_minutes: int = 120,
    attachments: list[str] = []  # NEW
) -> str:
    """Send email and wait for reply."""
    # ... existing validation code ...

    # Validate attachments BEFORE sending
    if attachments:
        errors = validate_attachments(attachments)
        if errors:
            error_msgs = [f"{e.path}: {e.reason}" for e in errors]
            raise ValueError(
                f"Attachment validation failed: " + "; ".join(error_msgs)
            )

    # ... existing code ...

    # Send email with attachments
    sender.send_email(
        to=config.receiver_email,
        subject=subject,
        body=body,
        attachments=attachments  # NEW
    )
    # ... rest of existing code ...


async def _send_teammates_email(
    to: str,
    subject: str,
    background: str,
    content: str,
    type: str,
    attachments: list[str] = []  # NEW
) -> str:
    """Send email to teammate (non-blocking)."""
    # ... existing validation code ...

    # Validate attachments BEFORE sending
    if attachments:
        errors = validate_attachments(attachments)
        if errors:
            error_msgs = [f"{e.path}: {e.reason}" for e in errors]
            raise ValueError(
                f"Attachment validation failed: " + "; ".join(error_msgs)
            )

    # ... existing code ...

    # Send email with attachments
    sender.send_email(
        to=resolved_email,
        subject=subject,
        body=body,
        attachments=attachments  # NEW
    )

    return f"Email sent to {to} ({resolved_email})"


@mcp.tool
async def mail_user_and_wait(
    _init_skill_invoked: bool,
    subject: str,
    background: str,
    content: str,
    type: str,
    timeout_minutes: int = 120,
    attachments: list[str] = []  # NEW
) -> str:
    """Send email to user and wait for reply.

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first.

    ⚠️ REQUIRED PARAMETERS (all must be provided in every call):
    - _init_skill_invoked: True if init skill was invoked ⚠️ REQUIRED
    - subject: Short summary for email subject ⚠️ REQUIRED
    - background: Context and progress status ⚠️ REQUIRED
    - content: The question or conclusion message ⚠️ REQUIRED
    - type: Must be "question" or "conclusion" ⚠️ REQUIRED
    - attachments: List of file paths to attach (optional, default: [])
      Max 15MB per file. Allowed types: text/code files, images/PDFs, compressed archives.
    - timeout_minutes: Maximum wait time (optional, default: 120)
    """
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-init to be invoked first.")
    return await _send_email_and_wait(subject, background, content, type, timeout_minutes, attachments)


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
    attachments: list[str] = []  # NEW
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
      Max 15MB per file. Allowed types: text/code files, images/PDFs, compressed archives.
    """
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

### 4. Modify: `src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md`

Add attachments parameter documentation:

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
    - Text/code: `.txt`, `.md`, `.py`, `.js`, `.json`, `.csv`, `.yaml`, `.yml`, `.xml`, `.html`, `.css`, `.sql`, `.sh`, `.bat`
    - Images: `.png`, `.jpg`, `.jpeg`, `.gif`, `.svg`, `.webp`, `.bmp`
    - PDFs: `.pdf`
    - Archives: `.zip`, `.tar`, `.gz`, `.7z`, `.tar.gz`, `.tar.bz2`, `.xz`
  - Example: `["/path/to/report.pdf", "/var/log/output.txt"]`
- `_init_skill_invoked`: MUST be set to `True` when calling from FastMCP
```

### 5. Modify: `src/claude_remote_control/assets/skills/claude-remote-control-team_rules/SKILL.md`

Add attachments to approval process:

```markdown
### Approval Process

1. **Show the draft**: Explain to the user in natural language the recipient, subject, content summary, AND attachments (if any)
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

AI: [calls mail_teammates with _user_check_and_approved=True]
```
```

## Testing

### Unit Tests: `tests/test_attachment_validator.py`

1. **Valid cases**: Single file, multiple files, various allowed types
2. **Invalid cases**:
   - File not found
   - Size exceeds 15MB
   - Disallowed file type (`.exe`, `.dll`)
   - Directory instead of file
   - Symlinks (should resolve to target file)
3. **Edge cases**:
   - Exactly 15MB file (should pass)
   - 15MB + 1 byte (should fail)
   - Empty list (should pass)

### Integration Tests: `tests/test_email_attachments.py`

1. Send email with single text attachment
2. Send email with multiple attachments
3. Verify attachments are properly MIME-encoded
4. Verify non-ASCII filenames are handled correctly

## Data Flow

```
MCP Tool Call (attachments=[])
  ↓
Validate attachments (validate_attachments())
  ↓
  ┌─ Valid? ── No → Raise ValueError with all errors
  ↓ Yes
Call EmailSender.send_email(attachments=[])
  ↓
  ┌─ For each attachment:
  │   ├─ Read file content
  │   ├─ Detect MIME type (using mimetypes)
  │   └─ Add to EmailMessage
  ↓
Send via SMTP
```

## Error Handling

- **Validation errors**: Raise `ValueError` with detailed message listing all invalid attachments
- **File read errors**: Propagate `OSError`
- **SMTP errors**: Propagate as-is
- **No partial sends**: Either all attachments succeed or email fails completely

## Configuration

Current design uses hardcoded constants (`MAX_SIZE_MB = 15`, `ALLOWED_EXTENSIONS`). If future configurability is needed, consider adding to `Config`:

```python
@dataclass
class AttachmentConfig:
    max_size_mb: int = 15
    allowed_extensions: list[str] = field(default_factory=list)
```
