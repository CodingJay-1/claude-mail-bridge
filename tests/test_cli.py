import pytest
from click.testing import CliRunner
from claude_remote_control.cli import main


@pytest.fixture
def cli_runner():
    """Fixture for CLI runner."""
    return CliRunner()


def test_cli_help():
    runner = CliRunner()
    result = runner.invoke(main, ['--help'])
    assert result.exit_code == 0
    assert 'claude-remote-control' in result.output.lower() or 'usage' in result.output.lower()


def test_cli_version():
    runner = CliRunner()
    result = runner.invoke(main, ['--version'])
    assert result.exit_code == 0
    assert '0.1.0' in result.output


def test_cli_without_command_shows_help():
    runner = CliRunner()
    result = runner.invoke(main, [])
    # When no config, setup runs; otherwise help is shown
    assert 'setup' in result.output.lower() or 'usage' in result.output.lower() or 'commands' in result.output.lower()


def test_start_command_exists():
    runner = CliRunner()
    result = runner.invoke(main, ['start', '--help'])
    assert result.exit_code == 0
    assert 'start' in result.output.lower()


def test_stop_command_exists():
    runner = CliRunner()
    result = runner.invoke(main, ['stop', '--help'])
    assert result.exit_code == 0
    assert 'stop' in result.output.lower()


def test_status_command_exists():
    runner = CliRunner()
    result = runner.invoke(main, ['status', '--help'])
    assert result.exit_code == 0
    assert 'status' in result.output.lower()


def test_dnd_command_exists():
    runner = CliRunner()
    result = runner.invoke(main, ['dnd', '--help'])
    assert result.exit_code == 0
    assert 'dnd' in result.output.lower()


def test_dnd_off_command():
    runner = CliRunner()
    result = runner.invoke(main, ['dnd', 'off'])
    assert result.exit_code == 0
    assert 'disabled' in result.output.lower()


def test_dnd_with_duration():
    runner = CliRunner()
    result = runner.invoke(main, ['dnd', '1h'])
    assert result.exit_code == 0
    assert '1h' in result.output


class TestPresenceCLI:
    def test_presence_set_away(self, cli_runner, tmp_path, monkeypatch):
        """Setting presence to away should succeed."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))
        result = cli_runner.invoke(main, ['presence', 'set', 'away'])
        assert result.exit_code == 0
        assert "away" in result.output.lower()

    def test_presence_set_online(self, cli_runner, tmp_path, monkeypatch):
        """Setting presence to online should succeed."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))
        result = cli_runner.invoke(main, ['presence', 'set', 'online'])
        assert result.exit_code == 0
        assert "online" in result.output.lower()

    def test_presence_get(self, cli_runner, tmp_path, monkeypatch):
        """Getting presence should show current mode."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        # Set to away first
        cli_runner.invoke(main, ['presence', 'set', 'away'])

        # Get should show away
        result = cli_runner.invoke(main, ['presence', 'get'])
        assert result.exit_code == 0
        assert "away" in result.output.lower()

    def test_presence_set_invalid(self, cli_runner, tmp_path, monkeypatch):
        """Setting invalid presence mode should fail."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))
        result = cli_runner.invoke(main, ['presence', 'set', 'invalid'])
        assert result.exit_code != 0
