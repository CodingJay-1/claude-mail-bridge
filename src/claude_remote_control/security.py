# src/claude_remote_control/security.py
"""Security utilities for command validation."""
import re
from typing import List

# Dangerous command patterns (regex)
DANGEROUS_PATTERNS: List[str] = [
    r'rm\s+-rf',           # Recursive force delete
    r'sudo\s+',            # Privilege escalation
    r'chmod\s+777',        # Dangerous permissions
    r'>\s*/dev/null',      # Redirect to null (hiding output)
    r'curl.*\|\s*(sh|bash)',      # Remote script execution via curl
    r'wget.*\|\s*(sh|bash)',      # Remote script execution via wget
    r'eval\s*\(',          # Dynamic code execution
    r'exec\s*\(',          # Dynamic code execution
]

# Maximum allowed command length
MAX_COMMAND_LENGTH = 1000


def is_command_safe(command: str) -> bool:
    """Check if a command is safe to execute.

    Args:
        command: The command string to validate.

    Returns:
        True if the command is considered safe, False otherwise.
    """
    # Check command length
    if len(command) > MAX_COMMAND_LENGTH:
        return False

    # Check against dangerous patterns
    for pattern in DANGEROUS_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return False

    return True
