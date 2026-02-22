"""Tests for teammates CLI commands."""
import pytest
from pathlib import Path
import json
from click.testing import CliRunner
from unittest.mock import patch
from claude_remote_control.cli import main
from claude_remote_control.config import load_config


def _create_test_config(config_dir: Path) -> Path:
    """Helper to create a test config file."""
    config = {
        "crc_email": {
            "smtp_host": "smtp.example.com",
            "smtp_port": 465,
            "imap_host": "imap.example.com",
            "imap_port": 993,
            "user": "system@example.com",
            "password": "test_password"
        },
        "receiver_email": "user@example.com",
        "machine_name": "test-machine",
        "poll_interval": 30,
        "log_file": "/tmp/test.log",
        "log_max_size_mb": 10,
        "teammates_mail_list": []
    }

    config_file = config_dir / "config.json"
    with open(config_file, 'w') as f:
        json.dump(config, f)
    return config_file


@patch('claude_remote_control.config.get_config_path')
def test_cli_teammates_add(mock_get_config_path):
    """Test adding a teammate via CLI."""
    runner = CliRunner()
    with runner.isolated_filesystem():
        # Create config directory and file
        config_dir = Path(".claude-remote-control")
        config_dir.mkdir()
        config_file = _create_test_config(config_dir)

        mock_get_config_path.return_value = config_file

        result = runner.invoke(main, ['teammates', 'add', 'test@example.com'])
        assert result.exit_code == 0
        assert 'Added' in result.output

        # Verify the email was actually added to config
        config = load_config(config_file)
        assert 'test@example.com' in config.teammates_mail_list


@patch('claude_remote_control.config.get_config_path')
def test_cli_teammates_add_duplicate(mock_get_config_path):
    """Test adding a duplicate teammate."""
    runner = CliRunner()
    with runner.isolated_filesystem():
        config_dir = Path(".claude-remote-control")
        config_dir.mkdir()
        config_file = _create_test_config(config_dir)

        mock_get_config_path.return_value = config_file

        # Add first time
        result1 = runner.invoke(main, ['teammates', 'add', 'test@example.com'])
        assert result1.exit_code == 0
        assert 'Added' in result1.output

        # Add duplicate
        result2 = runner.invoke(main, ['teammates', 'add', 'test@example.com'])
        assert result2.exit_code == 0
        assert 'already' in result2.output.lower()

        # Verify only one entry
        config = load_config(config_file)
        assert config.teammates_mail_list.count('test@example.com') == 1


@patch('claude_remote_control.config.get_config_path')
def test_cli_teammates_remove(mock_get_config_path):
    """Test removing a teammate."""
    runner = CliRunner()
    with runner.isolated_filesystem():
        config_dir = Path(".claude-remote-control")
        config_dir.mkdir()
        config_file = _create_test_config(config_dir)

        # Pre-add an email
        with open(config_file, 'r+') as f:
            data = json.load(f)
            data['teammates_mail_list'] = ['test@example.com']
            f.seek(0)
            json.dump(data, f)

        mock_get_config_path.return_value = config_file

        result = runner.invoke(main, ['teammates', 'remove', 'test@example.com'])
        assert result.exit_code == 0
        assert 'Removed' in result.output

        # Verify the email was removed
        config = load_config(config_file)
        assert 'test@example.com' not in config.teammates_mail_list


@patch('claude_remote_control.config.get_config_path')
def test_cli_teammates_remove_not_found(mock_get_config_path):
    """Test removing a teammate that doesn't exist."""
    runner = CliRunner()
    with runner.isolated_filesystem():
        config_dir = Path(".claude-remote-control")
        config_dir.mkdir()
        config_file = _create_test_config(config_dir)

        mock_get_config_path.return_value = config_file

        result = runner.invoke(main, ['teammates', 'remove', 'nonexistent@example.com'])
        assert result.exit_code == 0
        assert 'not found' in result.output.lower()


@patch('claude_remote_control.config.get_config_path')
def test_cli_teammates_list(mock_get_config_path):
    """Test listing teammates."""
    runner = CliRunner()
    with runner.isolated_filesystem():
        config_dir = Path(".claude-remote-control")
        config_dir.mkdir()
        config_file = _create_test_config(config_dir)

        mock_get_config_path.return_value = config_file

        # Test empty list
        result = runner.invoke(main, ['teammates', 'list'])
        assert result.exit_code == 0
        assert 'No teammates' in result.output

        # Add some teammates
        with open(config_file, 'r+') as f:
            data = json.load(f)
            data['teammates_mail_list'] = ['alice@example.com', 'bob@example.com']
            f.seek(0)
            json.dump(data, f)

        # Test list with items
        result = runner.invoke(main, ['teammates', 'list'])
        assert result.exit_code == 0
        assert 'alice@example.com' in result.output
        assert 'bob@example.com' in result.output


@patch('claude_remote_control.config.get_config_path')
def test_cli_teammates_no_config(mock_get_config_path):
    """Test teammates commands when no config exists."""
    runner = CliRunner()
    with runner.isolated_filesystem():
        # Don't create a config file
        config_dir = Path(".claude-remote-control")
        config_file = config_dir / "config.json"

        mock_get_config_path.return_value = config_file

        result = runner.invoke(main, ['teammates', 'list'])
        assert result.exit_code != 0
        assert 'Not configured' in result.output or 'setup' in result.output.lower()
