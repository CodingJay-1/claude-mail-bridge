# src/claude_remote_control/assets/mcps/presence_system/mcp.py
"""MCP server for presence state management."""
from fastmcp import FastMCP
from ....presence import PresenceManager

mcp = FastMCP("Presence System")

@mcp.tool
def get_presence() -> str:
    """Get user's current online status.

    Returns:
        "online" or "away"
    """
    return PresenceManager().get_mode()

@mcp.tool
def set_presence(mode: str) -> str:
    """Set user's online status.

    Args:
        mode: "online" or "away"

    Returns:
        Confirmation message
    """
    PresenceManager().set_mode(mode)
    return f"presence set to {mode}"

if __name__ == "__main__":
    mcp.run()
