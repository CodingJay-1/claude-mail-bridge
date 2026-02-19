"""MCP server for team management (teammates list)."""
import os
from pathlib import Path
import json
from typing import Optional
from fastmcp import FastMCP
from ....config import load_config, get_config_path

mcp = FastMCP("Team System")


def _validate_caller(caller_email: str, config) -> bool:
    """显式验证调用者来源。"""
    return caller_email == config.receiver_email


def _is_local_call() -> bool:
    """Check if call is from local (non-email) source."""
    # Local calls have a special header or environment variable
    return os.environ.get("CLAUDE_REMOTE_CONTROL_LOCAL", "") == "true"


async def _add_to_teammates(
    email: str,
    caller_email: Optional[str] = None
) -> str:
    """Add email to teammates list (implementation).

    Args:
        email: Email to add
        caller_email: Caller email for permission validation

    Returns:
        Success message

    Raises:
        PermissionError: Unauthorized caller
    """
    # Load config
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError("Not configured")

    config = load_config(config_path)

    # Permission check
    actual_caller = caller_email or os.environ.get("MCP_CALLER_EMAIL", "")
    if actual_caller and not _validate_caller(actual_caller, config) and not _is_local_call():
        raise PermissionError(
            f"Only {config.receiver_email} can modify teammates list. "
            "Current caller: {actual_caller}"
        )

    # Add email if not already in list
    if email not in config.teammates_mail_list:
        config.teammates_mail_list.append(email)
        _save_config(config_path, config)

    return f"Added {email} to teammates list"


async def _remove_from_teammates(
    email: str,
    caller_email: Optional[str] = None
) -> str:
    """Remove email from teammates list (implementation).

    Args:
        email: Email to remove
        caller_email: Caller email for permission validation

    Returns:
        Success message

    Raises:
        PermissionError: Unauthorized caller
    """
    # Load config
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError("Not configured")

    config = load_config(config_path)

    # Permission check
    actual_caller = caller_email or os.environ.get("MCP_CALLER_EMAIL", "")
    if actual_caller and not _validate_caller(actual_caller, config) and not _is_local_call():
        raise PermissionError(
            f"Only {config.receiver_email} can modify teammates list. "
            "Current caller: {actual_caller}"
        )

    # Remove email if in list
    if email in config.teammates_mail_list:
        config.teammates_mail_list.remove(email)
        _save_config(config_path, config)

    return f"Removed {email} from teammates list"


async def _get_teammates_list(
    caller_email: Optional[str] = None
) -> list[str]:
    """Get current teammates list (implementation).

    Args:
        caller_email: Caller email for permission validation

    Returns:
        Teammates email list

    Raises:
        PermissionError: Unauthorized caller (if read is restricted)
    """
    # Load config
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError("Not configured")

    config = load_config(config_path)

    # Note: Reading is allowed without permission check
    # Or restrict based on policy - current implementation allows all

    return config.teammates_mail_list.copy()


def _save_config(config_path: Path, config):
    """Save config to file."""
    with open(config_path, 'w') as f:
        json.dump({
            "email": {
                "smtp_host": config.email.smtp_host,
                "smtp_port": config.email.smtp_port,
                "imap_host": config.email.imap_host,
                "imap_port": config.email.imap_port,
                "user": config.email.user,
                "password": config.email.password
            },
            "receiver_email": config.receiver_email,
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
    caller_email: Optional[str] = None
) -> str:
    """添加邮箱到团队成员列表。

    Args:
        email: 要添加的邮箱
        caller_email: 调用者邮箱（用于权限验证）

    Returns:
        Success message

    Raises:
        PermissionError: 非授权调用者
    """
    return await _add_to_teammates(email, caller_email)


@mcp.tool
async def remove_from_teammates(
    email: str,
    caller_email: Optional[str] = None
) -> str:
    """从团队成员列表移除邮箱。

    Args:
        email: 要移除的邮箱
        caller_email: 调用者邮箱（用于权限验证）

    Returns:
        Success message

    Raises:
        PermissionError: 非授权调用者
    """
    return await _remove_from_teammates(email, caller_email)


@mcp.tool
async def get_teammates_list(
    caller_email: Optional[str] = None
) -> list[str]:
    """获取当前团队成员列表。

    Args:
        caller_email: 调用者邮箱（用于权限验证）

    Returns:
        Teammates email list

    Raises:
        PermissionError: 非授权调用者（读取受限时）
    """
    return await _get_teammates_list(caller_email)


if __name__ == "__main__":
    mcp.run()
