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
