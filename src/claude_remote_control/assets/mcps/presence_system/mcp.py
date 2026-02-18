# src/claude_remote_control/assets/mcps/presence_system/mcp.py
"""MCP server for presence state management."""
from fastmcp import FastMCP
from claude_remote_control.presence import PresenceManager

mcp = FastMCP("Presence System")

@mcp.tool
def get_presence() -> str:
    """获取用户当前在线状态。

    Returns:
        "online" 或 "away"
    """
    return PresenceManager().get_mode()

@mcp.tool
def set_presence(mode: str) -> str:
    """设置用户的在线状态。

    Args:
        mode: "online" 或 "away"

    Returns:
        确认信息
    """
    PresenceManager().set_mode(mode)
    return f"presence set to {mode}"

if __name__ == "__main__":
    mcp.run()
