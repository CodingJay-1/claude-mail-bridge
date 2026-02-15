"""Shared pytest fixtures for claude_remote_control tests."""
from unittest.mock import patch
import pytest


@pytest.fixture
def mock_imap():
    """Fixture for mocking IMAP connection."""
    with patch('claude_remote_control.email_service.imaplib.IMAP4_SSL') as mock:
        yield mock
