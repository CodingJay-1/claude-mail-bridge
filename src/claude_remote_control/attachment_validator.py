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
