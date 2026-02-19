"""Tests for configuration management."""
import json
import tempfile
from pathlib import Path


def test_config_teammates_mail_list_default():
    """Test that Config has teammates_mail_list field with default empty list."""
    from claude_remote_control.config import Config, EmailConfig
    config = Config(
        email=EmailConfig(
            smtp_host="smtp.example.com",
            smtp_port=465,
            imap_host="imap.example.com",
            imap_port=993,
            user="test@example.com",
            password="password"
        )
    )
    assert hasattr(config, 'teammates_mail_list')
    assert config.teammates_mail_list == []


def test_get_config_path():
    """Test getting default config path."""
    from claude_remote_control.config import get_config_path
    path = get_config_path()
    assert str(path).endswith(".claude-remote-control/config.json")
    assert path.expanduser().parent.name == ".claude-remote-control"


def test_load_config_from_file():
    """Test loading config from JSON file."""
    config_data = {
        "email": {
            "smtp_host": "smtp.qq.com",
            "smtp_port": 465,
            "imap_host": "imap.qq.com",
            "imap_port": 993,
            "user": "test@qq.com",
            "password": "test_auth_code"
        },
        "receiver_email": "user@example.com",
        "poll_interval": 30
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        f.flush()
        from claude_remote_control.config import load_config
        config = load_config(Path(f.name))

    assert config.email.smtp_host == "smtp.qq.com"
    assert config.email.smtp_port == 465
    assert config.email.imap_host == "imap.qq.com"
    assert config.email.imap_port == 993
    assert config.email.user == "test@qq.com"
    assert config.email.password == "test_auth_code"
    assert config.receiver_email == "user@example.com"
    assert config.poll_interval == 30


def test_config_teammates_mail_list_from_dict():
    """Test loading teammates_mail_list from dict."""
    from claude_remote_control.config import Config
    config_data = {
        "email": {
            "smtp_host": "smtp.example.com",
            "smtp_port": 465,
            "imap_host": "imap.example.com",
            "imap_port": 993,
            "user": "test@example.com",
            "password": "password"
        },
        "teammates_mail_list": ["alice@example.com", "bob@example.com"]
    }
    config = Config.from_dict(config_data)
    assert config.teammates_mail_list == ["alice@example.com", "bob@example.com"]


def test_config_teammates_mail_list_default_from_dict():
    """Test that teammates_mail_list defaults to empty list when not in dict."""
    from claude_remote_control.config import Config
    config_data = {
        "email": {
            "smtp_host": "smtp.example.com",
            "smtp_port": 465,
            "imap_host": "imap.example.com",
            "imap_port": 993,
            "user": "test@example.com",
            "password": "password"
        }
    }
    config = Config.from_dict(config_data)
    assert config.teammates_mail_list == []
