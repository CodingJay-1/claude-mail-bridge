# src/claude_remote_control/presence.py
"""Presence state management for V2 tiered collaboration."""
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Literal

VALID_MODES = Literal["online", "away"]


@dataclass
class PresenceState:
    mode: str
    updated_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            "mode": self.mode,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PresenceState":
        return cls(
            mode=data.get("mode", "online"),
            updated_at=datetime.fromisoformat(data["updated_at"]) if data.get("updated_at") else None
        )


class PresenceManager:
    """Manages user presence state for remote control."""

    def __init__(self, base_path: Optional[Path] = None):
        if base_path is None:
            # Check environment variable first
            env_dir = os.environ.get("CLAUDE_REMOTE_CONTROL_STATE_DIR")
            if env_dir:
                base_path = Path(env_dir)
            else:
                base_path = Path.home() / ".claude-remote-control"

        self.base_path = Path(base_path)
        self.state_file = self.base_path / "presence.json"
        self._ensure_dir()

    def _ensure_dir(self):
        """Ensure state directory exists."""
        self.base_path.mkdir(parents=True, exist_ok=True)

    def get_mode(self) -> str:
        """Get current presence mode, defaulting to 'online'."""
        state = self.get_state()
        return state.mode

    def get_state(self) -> PresenceState:
        """Get full presence state."""
        if not self.state_file.exists():
            return PresenceState(mode="online")

        try:
            with open(self.state_file) as f:
                data = json.load(f)
            return PresenceState.from_dict(data)
        except (json.JSONDecodeError, KeyError):
            return PresenceState(mode="online")

    def set_mode(self, mode: str) -> None:
        """Set presence mode."""
        if mode not in ("online", "away"):
            raise ValueError(f"Invalid presence mode: {mode}. Must be 'online' or 'away'.")

        state = PresenceState(
            mode=mode,
            updated_at=datetime.now(timezone.utc)
        )

        with open(self.state_file, 'w') as f:
            json.dump(state.to_dict(), f, indent=2)
