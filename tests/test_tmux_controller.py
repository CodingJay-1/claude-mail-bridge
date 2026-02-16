from unittest.mock import patch, MagicMock
from claude_remote_control.tmux_controller import TmuxController


def test_get_current_session():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(
            stdout='claude-dev\n',
            returncode=0
        )

        controller = TmuxController()
        session = controller.get_current_session()

        assert session == "claude-dev"


def test_get_current_session_returns_none_on_failure():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(
            stdout='',
            returncode=1
        )

        controller = TmuxController()
        session = controller.get_current_session()

        assert session is None


def test_send_keys():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(returncode=0)

        controller = TmuxController()
        result = controller.send_keys("test-session", "y")

        assert result is True
        assert mock_run.called
        # send_keys makes two calls: one for text, one for Enter
        # Check first call has the key "y"
        first_call = mock_run.call_args_list[0][0][0]
        assert "y" in first_call
        # Check second call has Enter
        second_call = mock_run.call_args_list[1][0][0]
        assert "Enter" in second_call


def test_send_keys_without_enter():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(returncode=0)

        controller = TmuxController()
        result = controller.send_keys("test-session", "command", enter=False)

        assert result is True
        call_args = mock_run.call_args[0][0]
        assert "Enter" not in call_args


def test_send_keys_returns_false_on_failure():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(returncode=1)

        controller = TmuxController()
        result = controller.send_keys("test-session", "y")

        assert result is False


def test_capture_pane():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(
            stdout='line1\nline2\nline3\n',
            returncode=0
        )

        controller = TmuxController()
        output = controller.capture_pane("test-session", lines=3)

        assert "line1" in output
        assert "line2" in output
        assert "line3" in output


def test_get_screen_hash():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(
            stdout='line1\nline2\nline3\n',
            returncode=0
        )

        controller = TmuxController()
        hash1 = controller.get_screen_hash("test-session", lines=3)
        hash2 = controller.get_screen_hash("test-session", lines=3)

        assert hash1 == hash2
        assert len(hash1) == 64  # sha256 produces 64 hex chars
