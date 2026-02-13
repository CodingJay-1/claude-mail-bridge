"""Tests for logging configuration."""
import logging
import tempfile
from pathlib import Path


def test_setup_logger_creates_file():
    """Test that setup_logger creates log file and writes to it."""
    from claude_remote_control.logging_config import setup_logger

    with tempfile.TemporaryDirectory() as tmpdir:
        log_path = Path(tmpdir) / "test.log"
        logger = setup_logger("test", log_path)

        logger.info("test message")

        assert log_path.exists()
        content = log_path.read_text()
        assert "test message" in content
        assert "INFO" in content
