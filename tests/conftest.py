"""Shared pytest fixtures for claude_remote_control tests."""
import sys
from pathlib import Path
from unittest.mock import patch
import pytest

# Ensure local src is imported before installed package
src_path = Path(__file__).parent.parent / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))


@pytest.fixture
def mock_imap():
    """Fixture for mocking IMAP connection."""
    with patch('claude_remote_control.email_service.imaplib.IMAP4_SSL') as mock:
        yield mock
