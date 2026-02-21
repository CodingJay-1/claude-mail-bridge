# src/claude_remote_control/danger.py
"""Dangerous command detection utilities."""
import logging
import re
from typing import List

logger = logging.getLogger(__name__)

# Dangerous command patterns (regex)
# Merged from security.py to unify security-related code
DANGEROUS_COMMANDS: List[str] = [
    r'rm\s+-rf',           # Recursive force delete
    r'sudo\s+',            # Privilege escalation
    r'chmod\s+777',        # Dangerous permissions
    r'>\s*/dev/null',      # Redirect to null (hiding output)
    r'curl.*\|\s*(sh|bash)',      # Remote script execution via curl
    r'wget.*\|\s*(sh|bash)',      # Remote script execution via wget
    r'eval\s*\(',          # Dynamic code execution
    r'exec\s*\(',          # Dynamic code execution
    r'mkfs',               # Filesystem creation commands
    r'dd\s+if=',           # dd command reading from input file (potentially dangerous)
]

# Maximum allowed command length (from security.py)
MAX_COMMAND_LENGTH = 1000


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


def is_command_safe(command: str) -> bool:
    """Check if a command is safe to execute.

    This function is kept for test compatibility only. It is not used in production.
    For production use, use is_dangerous_command().

    Args:
        command: The command string to validate.

    Returns:
        True if the command is considered safe, False otherwise.
    """
    # Check command length
    if len(command) > MAX_COMMAND_LENGTH:
        return False

    # Check against dangerous patterns
    for pattern in DANGEROUS_COMMANDS:
        if re.search(pattern, command, re.IGNORECASE):
            return False

    return True
