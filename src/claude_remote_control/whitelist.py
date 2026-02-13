import re
from typing import Any

# Whitelisted tools (always auto-approve)
WHITELISTED_TOOLS = {
    "Read",
    "Glob",
    "Grep",
    "Task",
}

# Whitelisted command patterns (regex)
WHITELISTED_COMMANDS = [
    r'^git\s+status\b',
    r'^git\s+diff\b',
    r'^git\s+log\b',
    r'^git\s+branch\b',
    r'^ls\b',
    r'^tree\b',
    r'^cat\b',
    r'^head\b',
    r'^tail\b',
    r'^pytest\b',
    r'^npm\s+test\b',
    r'^make\s+test\b',
    r'^pip\s+list\b',
    r'^npm\s+list\b',
]

# Dangerous command patterns (never whitelist even if matched above)
DANGEROUS_COMMANDS = [
    r'rm\s+-rf\s+/',
    r'rm\s+-rf\s+~',
    r'>\s*/dev/',
    r'mkfs',
    r'dd\s+if=',
]


def is_whitelisted(tool: str, args: dict[str, Any]) -> bool:
    """
    Check if a tool/request is whitelisted for auto-approval.

    Returns True if the operation is safe and should be auto-approved.
    """
    # Check if tool is in whitelist
    if tool in WHITELISTED_TOOLS:
        return True

    # For Bash commands, check pattern
    if tool == "Bash":
        command = args.get("command", "")

        # Check for dangerous commands first
        for pattern in DANGEROUS_COMMANDS:
            if re.search(pattern, command):
                return False

        # Check whitelisted patterns
        for pattern in WHITELISTED_COMMANDS:
            if re.search(pattern, command):
                return True

    return False
