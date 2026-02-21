# tests/test_danger.py
"""Tests for danger module - dangerous command detection."""
import pytest
from claude_remote_control.danger import is_dangerous_command, DANGEROUS_COMMANDS


class TestIsDangerousCommand:
    """Test suite for is_dangerous_command function."""

    def test_empty_string_returns_false(self):
        """Test that empty string returns False."""
        assert is_dangerous_command("") is False

    def test_none_returns_false(self):
        """Test that None returns False."""
        assert is_dangerous_command(None) is False

    def test_non_string_input_returns_false(self):
        """Test that non-string inputs return False."""
        assert is_dangerous_command(123) is False
        assert is_dangerous_command([]) is False
        assert is_dangerous_command({}) is False

    def test_dangerous_rm_rf_root(self):
        """Test that 'rm -rf /' returns True."""
        assert is_dangerous_command("rm -rf /") is True

    def test_dangerous_rm_rf_tilde(self):
        """Test that 'rm -rf ~' returns True."""
        assert is_dangerous_command("rm -rf ~") is True

    def test_dangerous_redirect_dev_null(self):
        """Test that '> /dev/null' returns True."""
        assert is_dangerous_command("> /dev/null") is True

    def test_dangerous_mkfs(self):
        """Test that 'mkfs' commands return True."""
        assert is_dangerous_command("mkfs.ext4 /dev/sda1") is True
        assert is_dangerous_command("mkfs.xfs /dev/sdb") is True

    def test_dangerous_dd_if(self):
        """Test that 'dd if=' commands return True."""
        assert is_dangerous_command("dd if=/dev/zero of=file") is True
        assert is_dangerous_command("dd if=/dev/sda of=backup.img") is True

    def test_safe_git_status(self):
        """Test that 'git status' returns False."""
        assert is_dangerous_command("git status") is False

    def test_safe_ls_la(self):
        """Test that 'ls -la' returns False."""
        assert is_dangerous_command("ls -la") is False

    def test_safe_echo_hello(self):
        """Test that 'echo hello' returns False."""
        assert is_dangerous_command("echo hello") is False

    def test_safe_cat_file(self):
        """Test that 'cat file.txt' returns False."""
        assert is_dangerous_command("cat file.txt") is False


class TestDangerousCommands:
    """Test that DANGEROUS_COMMANDS contains expected patterns."""

    def test_patterns_exist(self):
        """Verify dangerous patterns are defined."""
        assert len(DANGEROUS_COMMANDS) > 0

    def test_patterns_are_strings(self):
        """Verify all patterns are strings."""
        for pattern in DANGEROUS_COMMANDS:
            assert isinstance(pattern, str)

    def test_contains_rm_rf_root_pattern(self):
        """Verify 'rm -rf' pattern is included."""
        assert any(r'rm' in pattern and r'rf' in pattern for pattern in DANGEROUS_COMMANDS)

    def test_contains_rm_rf_tilde_pattern(self):
        """Verify 'rm -rf' pattern is included."""
        assert any(r'rm' in pattern and r'rf' in pattern for pattern in DANGEROUS_COMMANDS)

    def test_contains_sudo_pattern(self):
        """Verify 'sudo' pattern is included."""
        assert any(r'sudo' in pattern for pattern in DANGEROUS_COMMANDS)

    def test_contains_chmod_777_pattern(self):
        """Verify 'chmod 777' pattern is included."""
        assert any(r'chmod' in pattern and r'777' in pattern for pattern in DANGEROUS_COMMANDS)

    def test_contains_curl_pipe_sh_pattern(self):
        """Verify 'curl | sh' pattern is included."""
        assert any(r'curl' in pattern and r'sh' in pattern for pattern in DANGEROUS_COMMANDS)

    def test_contains_wget_pipe_sh_pattern(self):
        """Verify 'wget | sh' pattern is included."""
        assert any(r'wget' in pattern and r'sh' in pattern for pattern in DANGEROUS_COMMANDS)

    def test_contains_eval_pattern(self):
        """Verify 'eval' pattern is included."""
        assert any(r'eval' in pattern for pattern in DANGEROUS_COMMANDS)

    def test_contains_exec_pattern(self):
        """Verify 'exec' pattern is included."""
        assert any(r'exec' in pattern for pattern in DANGEROUS_COMMANDS)

    def test_contains_dev_redirect_pattern(self):
        """Verify '> /dev/' pattern is included."""
        assert any(r'/dev/' in pattern for pattern in DANGEROUS_COMMANDS)

    def test_contains_mkfs_pattern(self):
        """Verify 'mkfs' pattern is included."""
        assert any(r'mkfs' in pattern for pattern in DANGEROUS_COMMANDS)

    def test_contains_dd_if_pattern(self):
        """Verify 'dd if=' pattern is included."""
        assert any(r'dd' in pattern and r'if=' in pattern for pattern in DANGEROUS_COMMANDS)
