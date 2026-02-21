# src/claude_remote_control/danger.py
"""Dangerous command detection utilities."""
import logging
import re
from typing import List

logger = logging.getLogger(__name__)

# Dangerous command patterns (regex)
DANGEROUS_COMMANDS: List[str] = [
    r'rm\s+-rf\s+/',     # Recursive force delete from root
    r'rm\s+-rf\s+~',     # Recursive force delete from home
    r'>\s*/dev/',        # Redirect to /dev/ (hiding output or writing to devices)
    r'mkfs',             # Filesystem creation commands
    r'dd\s+if=',         # dd command reading from input file (potentially dangerous)
]


def is_dangerous_command(command: str) -> bool:
    """Check if a command contains dangerous patterns.

    Args:
        command: The command string to validate.

    Returns:
        True if the command matches dangerous patterns, False otherwise.
    """
    # Handle None or non-string inputs
    if not isinstance(command, str):
        return False

    # Handle empty string
    if not command:
        return False

    # Check against dangerous patterns
    for pattern in DANGEROUS_COMMANDS:
        try:
            if re.search(pattern, command, re.IGNORECASE):
                return True
        except re.error as e:
            logger.warning(f"Invalid regex pattern: {pattern}, error: {e}")

    return False
