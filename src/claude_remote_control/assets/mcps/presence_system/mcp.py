# src/claude_remote_control/assets/mcps/presence_system/mcp.py
"""MCP server for presence state management."""
from fastmcp import FastMCP
from ....presence import PresenceManager

mcp = FastMCP("Presence System")

PRECONDITION_NOTE = """
⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first."""

@mcp.tool
def get_presence() -> str:
    """Get user's current online status.

    Returns:
        "online" or "away"

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first."""
    return PresenceManager().get_mode()

@mcp.tool
def set_presence(mode: str) -> str:
    """Set user's online status.

    Args:
        mode: "online" or "away"

    Returns:
        Confirmation message

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first."""
    PresenceManager().set_mode(mode)
    return f"presence set to {mode}"

if __name__ == "__main__":
    mcp.run()
