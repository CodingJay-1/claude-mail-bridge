"""Tests for configuration management."""
import json
import os
import tempfile
from pathlib import Path
from unittest import mock


def test_config_teammates_mail_list_default():
    """Test that Config has teammates_mail_list field with default empty list."""
    from claude_remote_control.config import Config, EmailConfig
    with mock.patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'test_password'}):
        config = Config(
            email=EmailConfig(
                smtp_host="smtp.example.com",
                smtp_port=465,
                imap_host="imap.example.com",
                imap_port=993,
                user="test@example.com"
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
            "user": "test@qq.com"
        },
        "receiver_email": "user@example.com",
        "poll_interval": 30
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        f.flush()
        from claude_remote_control.config import load_config
        with mock.patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'test_auth_code'}):
            config = load_config(Path(f.name))

            assert config.email.smtp_host == "smtp.qq.com"
            assert config.email.smtp_port == 465
            assert config.email.imap_host == "imap.qq.com"
            assert config.email.imap_port == 993
            assert config.email.user == "test@qq.com"
            assert config.email.password == "test_auth_code"
            assert config.receiver_email == "user@example.com"
            assert config.poll_interval == 30


def test_load_config_from_file_with_crc_email_key():
    """Test loading config from JSON file with new crc_email key."""
    config_data = {
        "crc_email": {
            "smtp_host": "smtp.qq.com",
            "smtp_port": 465,
            "imap_host": "imap.qq.com",
            "imap_port": 993,
            "user": "test@qq.com"
        },
        "receiver_email": "user@example.com",
        "poll_interval": 30
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        f.flush()
        from claude_remote_control.config import load_config
        with mock.patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'test_auth_code'}):
            config = load_config(Path(f.name))

            assert config.email.smtp_host == "smtp.qq.com"
            assert config.email.smtp_port == 465
            assert config.email.imap_host == "imap.qq.com"
            assert config.email.imap_port == 993
            assert config.email.user == "test@qq.com"
            assert config.email.password == "test_auth_code"


def test_config_teammates_mail_list_from_dict():
    """Test loading teammates_mail_list from dict."""
    from claude_remote_control.config import Config
    config_data = {
        "email": {
            "smtp_host": "smtp.example.com",
            "smtp_port": 465,
            "imap_host": "imap.example.com",
            "imap_port": 993,
            "user": "test@example.com"
        },
        "teammates_mail_list": ["alice@example.com", "bob@example.com"]
    }
    with mock.patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'test_password'}):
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
            "user": "test@example.com"
        }
    }
    with mock.patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'test_password'}):
        config = Config.from_dict(config_data)
        assert config.teammates_mail_list == []


def test_config_receiver_alias_field():
    """Test that Config has receiver_alias field with default empty string."""
    from claude_remote_control.config import Config, EmailConfig
    with mock.patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'test_password'}):
        config = Config(
            email=EmailConfig(
                smtp_host="smtp.example.com",
                smtp_port=465,
                imap_host="imap.example.com",
                imap_port=993,
                user="test@example.com"
            )
        )
        assert hasattr(config, 'receiver_alias')
        assert config.receiver_alias == ""


def test_config_receiver_alias_from_dict():
    """Test loading receiver_alias from dict."""
    from claude_remote_control.config import Config
    config_data = {
        "email": {
            "smtp_host": "smtp.example.com",
            "smtp_port": 465,
            "imap_host": "imap.example.com",
            "imap_port": 993,
            "user": "test@example.com"
        },
        "receiver_alias": "John Doe"
    }
    with mock.patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'test_password'}):
        config = Config.from_dict(config_data)
        assert config.receiver_alias == "John Doe"


def test_config_receiver_alias_default_from_dict():
    """Test that receiver_alias defaults to empty string when not in dict."""
    from claude_remote_control.config import Config
    config_data = {
        "email": {
            "smtp_host": "smtp.example.com",
            "smtp_port": 465,
            "imap_host": "imap.example.com",
            "imap_port": 993,
            "user": "test@example.com"
        }
    }
    with mock.patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'test_password'}):
        config = Config.from_dict(config_data)
        assert config.receiver_alias == ""


def test_load_config_with_receiver_alias():
    """Test loading config from JSON file with receiver_alias."""
    config_data = {
        "email": {
            "smtp_host": "smtp.qq.com",
            "smtp_port": 465,
            "imap_host": "imap.qq.com",
            "imap_port": 993,
            "user": "test@qq.com"
        },
        "receiver_email": "user@example.com",
        "receiver_alias": "Alice Smith",
        "poll_interval": 30
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(config_data, f)
        f.flush()
        from claude_remote_control.config import load_config
        with mock.patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'test_auth_code'}):
            config = load_config(Path(f.name))

            assert config.email.smtp_host == "smtp.qq.com"
            assert config.email.smtp_port == 465
            assert config.email.imap_host == "imap.qq.com"
            assert config.email.imap_port == 993
            assert config.email.user == "test@qq.com"
            assert config.email.password == "test_auth_code"
            assert config.receiver_email == "user@example.com"
            assert config.receiver_alias == "Alice Smith"
            assert config.poll_interval == 30


def test_email_password_from_env():
    """Test that password is read from environment variable."""
    from claude_remote_control.config import EmailConfig

    # Test with env var set
    with mock.patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'my_secret_password'}):
        config = EmailConfig(
            smtp_host="smtp.example.com",
            smtp_port=465,
            imap_host="imap.example.com",
            imap_port=993,
            user="test@example.com"
        )
        assert config.password == "my_secret_password"


def test_email_password_missing_env():
    """Test that missing env var raises ValueError."""
    from claude_remote_control.config import EmailConfig

    # Test with env var not set
    with mock.patch.dict(os.environ, {}, clear=True):
        # Remove CRC_SMTP_PASSWORD if it exists
        os.environ.pop('CRC_SMTP_PASSWORD', None)
        config = EmailConfig(
            smtp_host="smtp.example.com",
            smtp_port=465,
            imap_host="imap.example.com",
            imap_port=993,
            user="test@example.com"
        )
        try:
            _ = config.password
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "CRC_SMTP_PASSWORD" in str(e)
