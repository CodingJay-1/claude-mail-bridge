# src/claude_remote_control/assets/mcps/presence_system/mcp.py
"""MCP server for presence state management."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from fastmcp import FastMCP
from ....presence import PresenceManager
from ....state import StateManager
from ....tmux_controller import TmuxController

mcp = FastMCP("Presence System")

PRECONDITION_NOTE = """
⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first."""

# Helper function to get current session ID
def _get_current_session_id() -> str:
    """Get current session ID by finding active session for current tmux."""
    tmux = TmuxController()
    tmux_session_id = tmux.get_current_session_id()

    state_manager = StateManager(Path.home() / ".claude-remote-control")
    session = state_manager.find_active_session_by_tmux(tmux_session_id)

    if not session:
        raise RuntimeError(f"No active session found for tmux_session_id={tmux_session_id}")

    return session.id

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

@mcp.tool
def set_dnd_mode(
    mode: str,
    duration_minutes: int = None,
    _init_skill_invoked: bool = False
) -> str:
    """Set do-not-disturb mode for current session.

    ⚠️ REQUIRED PARAMETERS:
        _init_skill_invoked: bool - MUST be True when called from FastMCP

    Args:
        mode: "off" (disable), "on" (permanent), "fixed" (timed), "auto" (follow presence)
        duration_minutes: Duration in minutes (required when mode="fixed")
        _init_skill_invoked: Flag indicating if init skill was invoked

    Returns:
        Confirmation message

    Raises:
        RuntimeError: If _init_skill_invoked is False or no active session found
        ValueError: If mode is invalid or duration_minutes missing for "fixed" mode

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-init to be invoked first.")

    if mode not in ("off", "on", "fixed", "auto"):
        raise ValueError(f"Invalid mode: {mode}. Must be 'off', 'on', 'fixed', or 'auto'.")

    if mode == "fixed" and duration_minutes is None:
        raise ValueError("duration_minutes is required when mode='fixed'.")

    # Get current session ID
    session_id = _get_current_session_id()

    # Load and update session
    state_manager = StateManager(Path.home() / ".claude-remote-control")
    session = state_manager.load_session(session_id)

    if not session:
        raise RuntimeError(f"Session {session_id} not found.")

    # Update DND settings
    if mode == "fixed":
        dnd_until = datetime.now(timezone.utc) + timedelta(minutes=duration_minutes)
        session.dnd_mode = mode
        session.dnd_until = dnd_until
    else:
        session.dnd_mode = mode
        session.dnd_until = None

    state_manager.save_session(session)
    return f"DND mode set to {mode}"

if __name__ == "__main__":
    mcp.run()
