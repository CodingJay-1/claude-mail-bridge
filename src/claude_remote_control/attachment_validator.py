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

# Maximum total size of all attachments in MB
MAX_TOTAL_SIZE_MB = 15
MAX_TOTAL_SIZE_BYTES = MAX_TOTAL_SIZE_MB * 1024 * 1024

# Maximum number of attachments
MAX_ATTACHMENT_COUNT = 10


@dataclass
class AttachmentValidationError:
    """Error details for failed attachment validation."""
    path: str
    reason: str


def validate_attachments(file_paths: list[str]) -> list[AttachmentValidationError]:
    """Validate all attachments against size, type and count constraints.

    Args:
        file_paths: List of file paths to validate

    Returns:
        Empty list if all valid, or list of errors describing why validation failed
    """
    errors = []

    # Check attachment count
    if len(file_paths) > MAX_ATTACHMENT_COUNT:
        errors.append(AttachmentValidationError(
            "",
            f"Too many attachments: {len(file_paths)} exceeds limit of {MAX_ATTACHMENT_COUNT}"
        ))
        return errors  # Early return, no need to check individual files

    total_size = 0
    valid_files = []

    # First pass: check existence, type, and accumulate sizes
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

        # Check file type by extension
        suffix = path.suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            errors.append(AttachmentValidationError(
                path_str,
                f"File type '{suffix}' not allowed"
            ))
            continue

        # Accumulate size for total check
        file_size = path.stat().st_size
        total_size += file_size
        valid_files.append((path_str, file_size))

    # Check total size
    if total_size > MAX_TOTAL_SIZE_BYTES:
        total_size_mb = total_size / 1024 / 1024
        errors.insert(0, AttachmentValidationError(
            "",
            f"Total size {total_size_mb:.2f}MB exceeds {MAX_TOTAL_SIZE_MB}MB limit"
        ))

    return errors
