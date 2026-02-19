"""Centralized path management for claude-remote-control."""

from pathlib import Path

# Base directory
BASE_DIR = Path.home() / ".claude-remote-control"

# Logs directory
LOGS_DIR = BASE_DIR / "logs"

# Log files
DAEMON_LOG = LOGS_DIR / "daemon.log"
HOOK_LOG = LOGS_DIR / "hook.log"
BATCH_SENDER_LOG = LOGS_DIR / "batch_sender.log"
SESSION_START_LOG = LOGS_DIR / "session_start.log"

# Data files
CONFIG_FILE = BASE_DIR / "config.json"
PRESENCE_FILE = BASE_DIR / "presence.json"
PROCESSED_EMAILS_FILE = BASE_DIR / "processed_emails.json"

# Debug files (written to base dir, not logs)
DEBUG_HOOK_INPUT = BASE_DIR / "debug_hook_input.json"

# Data directories
SESSIONS_DIR = BASE_DIR / "sessions"
REQUESTS_DIR = BASE_DIR / "requests"
PENDING_DIR = BASE_DIR / "pending"
TEAMMATES_CONVERSATIONS_DIR = BASE_DIR / "teammates_conversations"


def ensure_dirs():
    """Ensure all required directories exist."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    REQUESTS_DIR.mkdir(parents=True, exist_ok=True)
    PENDING_DIR.mkdir(parents=True, exist_ok=True)
    TEAMMATES_CONVERSATIONS_DIR.mkdir(parents=True, exist_ok=True)  # Add this
