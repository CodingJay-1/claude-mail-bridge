import re
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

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

# Path to user whitelist file
USER_WHITELIST_PATH = Path.home() / ".claude-remote-control" / "user_whitelist.json"


def _load_user_whitelist() -> dict:
    """Load user-defined whitelist from file."""
    if not USER_WHITELIST_PATH.exists():
        return {"tools": [], "commands": []}
    try:
        with open(USER_WHITELIST_PATH) as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Failed to load user whitelist: {e}")
        return {"tools": [], "commands": []}


def _save_user_whitelist(data: dict) -> None:
    """Save user-defined whitelist to file."""
    USER_WHITELIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(USER_WHITELIST_PATH, 'w') as f:
            json.dump(data, f, indent=2)
        logger.info(f"Saved user whitelist to {USER_WHITELIST_PATH}")
    except Exception as e:
        logger.error(f"Failed to save user whitelist: {e}")


def add_to_whitelist(tool: str, args: dict[str, Any]) -> bool:
    """
    Add a tool/command to the user whitelist.

    Args:
        tool: The tool name (e.g., "Bash", "Write")
        args: The tool arguments

    Returns:
        True if successfully added, False otherwise
    """
    # Load existing whitelist
    whitelist = _load_user_whitelist()

    # For Bash commands, add the specific command pattern
    if tool == "Bash":
        command = args.get("command", "")
        if command:
            # Escape the command for regex matching (exact match)
            pattern = f"^{re.escape(command)}$"
            if pattern not in whitelist.get("commands", []):
                whitelist.setdefault("commands", []).append(pattern)
                logger.info(f"Added command to whitelist: {command}")
    else:
        # For other tools, add the tool name
        if tool not in whitelist.get("tools", []):
            whitelist.setdefault("tools", []).append(tool)
            logger.info(f"Added tool to whitelist: {tool}")

    # Save updated whitelist
    _save_user_whitelist(whitelist)
    return True


def is_whitelisted(tool: str, args: dict[str, Any]) -> bool:
    """
    Check if a tool/request is whitelisted for auto-approval.

    Returns True if the operation is safe and should be auto-approved.
    """
    # Check built-in tool whitelist
    if tool in WHITELISTED_TOOLS:
        return True

    # Check user-defined whitelist
    user_whitelist = _load_user_whitelist()
    if tool in user_whitelist.get("tools", []):
        return True

    # For Bash commands, check patterns
    if tool == "Bash":
        command = args.get("command", "")

        # Check for dangerous commands first
        for pattern in DANGEROUS_COMMANDS:
            if re.search(pattern, command):
                return False

        # Check built-in whitelisted patterns
        for pattern in WHITELISTED_COMMANDS:
            if re.search(pattern, command):
                return True

        # Check user-defined command patterns
        for pattern in user_whitelist.get("commands", []):
            try:
                if re.search(pattern, command):
                    return True
            except re.error:
                logger.warning(f"Invalid regex pattern in whitelist: {pattern}")

    return False
