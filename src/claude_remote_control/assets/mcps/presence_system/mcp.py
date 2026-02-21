# src/claude_remote_control/assets/mcps/presence_system/mcp.py
"""MCP server for presence state management."""
from fastmcp import FastMCP
from ....presence import PresenceManager

mcp = FastMCP("Presence System")

PRECONDITION_NOTE = """
⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first."""

@mcp.tool
def get_presence(_init_skill_invoked: bool = False) -> str:
    """Get user's current online status.

    ⚠️ REQUIRED PARAMETERS:
        _init_skill_invoked: bool - MUST be True when called from FastMCP

    Args:
        _init_skill_invoked: Flag indicating if init skill was invoked

    Returns:
        "online" or "away"

    Raises:
        RuntimeError: If _init_skill_invoked is False

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-init to be invoked first.")
    return PresenceManager().get_mode()

@mcp.tool
def set_presence(mode: str, _init_skill_invoked: bool = False) -> str:
    """Set user's online status.

    ⚠️ REQUIRED PARAMETERS:
        _init_skill_invoked: bool - MUST be True when called from FastMCP

    Args:
        mode: "online" or "away"
        _init_skill_invoked: Flag indicating if init skill was invoked

    Returns:
        Confirmation message

    Raises:
        RuntimeError: If _init_skill_invoked is False

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-init to be invoked first.")
    PresenceManager().set_mode(mode)
    return f"presence set to {mode}"

if __name__ == "__main__":
    mcp.run()
