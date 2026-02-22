"""MCP server for team management (teammates list)."""
import os
from pathlib import Path
import json
from typing import Optional, Union
from fastmcp import FastMCP
from ....config import load_config, get_config_path

mcp = FastMCP("Team System")

PRECONDITION_NOTE = """
⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init and /claude-remote-control-team_rules to be invoked first."""


def _validate_caller(caller_email: str, config) -> bool:
    """Explicitly validate caller source."""
    return caller_email == config.receiver_email


def _is_local_call() -> bool:
    """Check if call is from local (non-email) source."""
    return os.environ.get("CLAUDE_REMOTE_CONTROL_LOCAL", "") == "true"


async def _add_to_teammates(
    email: str,
    alias: Optional[str] = None,
    caller_email: Optional[str] = None
) -> str:
    """Add teammate to list (implementation).

    Args:
        email: Email to add
        alias: Friendly name/alias (optional)
        caller_email: Caller email for permission validation

    Returns:
        Success message

    Raises:
        PermissionError: Unauthorized caller
        ValueError: Email or alias already exists
    """
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError("Not configured")

    config = load_config(config_path)

    # Permission check
    actual_caller = caller_email or os.environ.get("MCP_CALLER_EMAIL", "")
    if actual_caller and not _validate_caller(actual_caller, config) and not _is_local_call():
        raise PermissionError(
            f"Only {config.receiver_email} can modify teammates list. "
            f"Current caller: {actual_caller}"
        )

    # Check if email already exists
    if config.is_teammate_email_exists(email):
        raise ValueError(f"Email '{email}' already exists in teammates list")

    # Check if alias already exists (if provided)
    if alias and config.is_teammate_alias_exists(alias):
        raise ValueError(f"Alias '{alias}' already exists in teammates list")

    # Add teammate
    if alias:
        config.teammates_mail_list.append({"email": email, "alias": alias})
        _save_config(config_path, config)
        return f"Added '{alias}' ({email}) to teammates list"
    else:
        config.teammates_mail_list.append(email)
        _save_config(config_path, config)
        return f"Added {email} to teammates list"


async def _remove_from_teammates(
    identifier: str,
    caller_email: Optional[str] = None
) -> str:
    """Remove teammate from list by email or alias.

    Args:
        identifier: Email address or alias to remove
        caller_email: Caller email for permission validation

    Returns:
        Success message

    Raises:
        PermissionError: Unauthorized caller
        ValueError: Not found
    """
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError("Not configured")

    config = load_config(config_path)

    # Permission check
    actual_caller = caller_email or os.environ.get("MCP_CALLER_EMAIL", "")
    if actual_caller and not _validate_caller(actual_caller, config) and not _is_local_call():
        raise PermissionError(
            f"Only {config.receiver_email} can modify teammates list. "
            f"Current caller: {actual_caller}"
        )

    # Find and remove by email or alias
    for i, item in enumerate(config.teammates_mail_list):
        if isinstance(item, str):
            if item == identifier:
                config.teammates_mail_list.pop(i)
                _save_config(config_path, config)
                return f"Removed {identifier} from teammates list"
        elif isinstance(item, dict):
            if item.get("email") == identifier or item.get("alias") == identifier:
                email = item.get("email")
                alias = item.get("alias", "")
                config.teammates_mail_list.pop(i)
                _save_config(config_path, config)
                if alias:
                    return f"Removed '{alias}' ({email}) from teammates list"
                return f"Removed {email} from teammates list"

    raise ValueError(f"'{identifier}' not found in teammates list")


async def _get_teammates_list(
    caller_email: Optional[str] = None
) -> list[dict]:
    """Get current teammates list with aliases.

    Args:
        caller_email: Caller email for permission validation

    Returns:
        List of dicts with email and alias (if set)
    """
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError("Not configured")

    config = load_config(config_path)

    # Normalize to list of dicts
    result = []
    for item in config.teammates_mail_list:
        if isinstance(item, str):
            result.append({"email": item, "alias": ""})
        elif isinstance(item, dict):
            result.append({
                "email": item.get("email", ""),
                "alias": item.get("alias", "")
            })

    return result


def _save_config(config_path: Path, config):
    """Save config to file."""
    with open(config_path, 'w') as f:
        json.dump({
            "crc_email": {
                "smtp_host": config.email.smtp_host,
                "smtp_port": config.email.smtp_port,
                "imap_host": config.email.imap_host,
                "imap_port": config.email.imap_port,
                "user": config.email.user,
                "password": config.email.password
            },
            "receiver_email": config.receiver_email,
            "receiver_alias": config.receiver_alias,
            "machine_name": config.machine_name,
            "poll_interval": config.poll_interval,
            "log_file": config.log_file,
            "log_max_size_mb": config.log_max_size_mb,
            "teammates_mail_list": config.teammates_mail_list
        }, f, indent=2)


# MCP tool wrappers
@mcp.tool
async def add_to_teammates(
    email: str,
    alias: Optional[str] = None,
    caller_email: Optional[str] = None,
    _init_skill_invoked: bool = False,
    _team_rules_skill_invoked: bool = False
) -> str:
    """Add teammate to team members list.

    ⚠️ REQUIRED PARAMETERS:
        _init_skill_invoked: bool - MUST be True when called from FastMCP
        _team_rules_skill_invoked: bool - MUST be True when called from FastMCP

    Args:
        email: Email address
        alias: Friendly name/alias (optional)
        caller_email: Caller email (for permission validation)
        _init_skill_invoked: Flag indicating if init skill was invoked
        _team_rules_skill_invoked: Flag indicating if team_rules skill was invoked

    Returns:
        Success message

    Raises:
        PermissionError: Unauthorized caller
        ValueError: Email or alias already exists
        RuntimeError: If _init_skill_invoked or _team_rules_skill_invoked is False

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init and /claude-remote-control-team_rules to be invoked first."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-init to be invoked first.")
    if not _team_rules_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-team_rules to be invoked first.")
    return await _add_to_teammates(email, alias, caller_email)


@mcp.tool
async def remove_from_teammates(
    identifier: str,
    caller_email: Optional[str] = None,
    _init_skill_invoked: bool = False,
    _team_rules_skill_invoked: bool = False
) -> str:
    """Remove teammate from team members list (supports email or alias).

    ⚠️ REQUIRED PARAMETERS:
        _init_skill_invoked: bool - MUST be True when called from FastMCP
        _team_rules_skill_invoked: bool - MUST be True when called from FastMCP

    Args:
        identifier: Email address or alias
        caller_email: Caller email (for permission validation)
        _init_skill_invoked: Flag indicating if init skill was invoked
        _team_rules_skill_invoked: Flag indicating if team_rules skill was invoked

    Returns:
        Success message

    Raises:
        PermissionError: Unauthorized caller
        ValueError: Not found
        RuntimeError: If _init_skill_invoked or _team_rules_skill_invoked is False

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init and /claude-remote-control-team_rules to be invoked first."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-init to be invoked first.")
    if not _team_rules_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-team_rules to be invoked first.")
    return await _remove_from_teammates(identifier, caller_email)


@mcp.tool
async def get_teammates_list(
    caller_email: Optional[str] = None,
    _init_skill_invoked: bool = False,
    _team_rules_skill_invoked: bool = False
) -> list[dict]:
    """Get current team members list.

    ⚠️ REQUIRED PARAMETERS:
        _init_skill_invoked: bool - MUST be True when called from FastMCP
        _team_rules_skill_invoked: bool - MUST be True when called from FastMCP

    Args:
        caller_email: Caller email (for permission validation)
        _init_skill_invoked: Flag indicating if init skill was invoked
        _team_rules_skill_invoked: Flag indicating if team_rules skill was invoked

    Returns:
        Teammates list, each item contains email and alias

    Raises:
        RuntimeError: If _init_skill_invoked or _team_rules_skill_invoked is False

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init and /claude-remote-control-team_rules to be invoked first."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-init to be invoked first.")
    if not _team_rules_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-team_rules to be invoked first.")
    return await _get_teammates_list(caller_email)


if __name__ == "__main__":
    mcp.run()
