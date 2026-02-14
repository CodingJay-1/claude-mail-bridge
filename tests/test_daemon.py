import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
from claude_remote_control.daemon import Daemon
from claude_remote_control.config import Config, EmailConfig


def test_daemon_initialization():
    config = Config(
        email=EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com",
            password="test"
        ),
        receiver_email="user@example.com"
    )

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.config == config


def test_daemon_stop_sets_running_false():
    config = Config(
        email=EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com",
            password="test"
        ),
        receiver_email="user@example.com"
    )

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.running is False

    daemon.stop()
    assert daemon.running is False


def test_daemon_has_state_manager():
    config = Config(
        email=EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com",
            password="test"
        ),
        receiver_email="user@example.com"
    )

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.state_manager is not None


def test_daemon_has_email_sender():
    config = Config(
        email=EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com",
            password="test"
        ),
        receiver_email="user@example.com"
    )

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.email_sender is not None


def test_daemon_has_email_receiver():
    config = Config(
        email=EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com",
            password="test"
        ),
        receiver_email="user@example.com"
    )

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.email_receiver is not None


def test_daemon_has_tmux_controller():
    config = Config(
        email=EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com",
            password="test"
        ),
        receiver_email="user@example.com"
    )

    daemon = Daemon(config, Path(tempfile.mkdtemp()))
    assert daemon.tmux is not None


def test_find_option_number():
    """Test finding option number for a keyword."""
    daemon = Daemon.__new__(Daemon)  # Create instance without __init__

    screen = "Do you want to proceed?\n1. Yes\n2. No\n3. Always"
    assert daemon._find_option_number(screen, "Yes") == '1'
    assert daemon._find_option_number(screen, "No") == '2'
    assert daemon._find_option_number(screen, "Always") == '3'


def test_find_option_number_case_insensitive():
    """Test that keyword matching is case-insensitive."""
    daemon = Daemon.__new__(Daemon)

    screen = "1. YES\n2. no\n3. Always"
    assert daemon._find_option_number(screen, "yes") == '1'
    assert daemon._find_option_number(screen, "NO") == '2'


def test_find_option_number_not_found():
    """Test that None is returned when keyword is not found."""
    daemon = Daemon.__new__(Daemon)

    screen = "1. Yes\n2. No"
    assert daemon._find_option_number(screen, "Always") is None


def test_find_option_number_with_extra_spaces():
    """Test that extra spaces between number and keyword are handled."""
    daemon = Daemon.__new__(Daemon)

    screen = "1.   Yes\n2.  No"
    assert daemon._find_option_number(screen, "Yes") == '1'
    assert daemon._find_option_number(screen, "No") == '2'
