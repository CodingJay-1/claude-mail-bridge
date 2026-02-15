# src/claude_remote_control/mcps/remote_control.py
"""FastMCP server for Claude Remote Control."""
import os
from typing import Optional

from fastmcp import FastMCP

mcp = FastMCP("Claude Remote Control")


@mcp.tool
def ask_user_and_wait(
    question: str,
    context: Optional[str] = None,
    timeout_minutes: int = 60
) -> str:
    """发送邮件询问用户并等待回复。

    用于用户不在终端时获取输入。发送带 #ticket_xxx ID 的邮件，
    然后阻塞等待用户回复。

    Args:
        question: 要问用户的问题
        context: 背景信息，解释为什么问这个问题
        timeout_minutes: 最长等待时间（分钟）

    Returns:
        用户的回复内容

    Raises:
        RuntimeError: 不在 tmux 环境中或未配置
        TimeoutError: 超时未收到回复
    """
    from ..mcp_server import AskUserAndWaitTool

    tool = AskUserAndWaitTool()
    return tool.execute(question, context, timeout_minutes)


@mcp.tool
def get_presence() -> str:
    """获取用户当前在线状态。

    Returns:
        "online" 或 "away"
    """
    from ..presence import PresenceManager

    return PresenceManager().get_mode()


if __name__ == "__main__":
    mcp.run()
