"""State management for sessions and requests."""
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
import json
from typing import Optional


@dataclass
class Session:
    id: str
    status: str  # active, waiting_permission, stopped
    project: str
    branch: str
    working_dir: str
    tmux_session: str
    started_at: datetime
    stopped_at: Optional[datetime] = None
    dnd_until: Optional[datetime] = None
    email_thread_id: Optional[str] = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["started_at"] = self.started_at.isoformat() if self.started_at else None
        data["stopped_at"] = self.stopped_at.isoformat() if self.stopped_at else None
        data["dnd_until"] = self.dnd_until.isoformat() if self.dnd_until else None
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Session":
        return cls(
            id=data["id"],
            status=data["status"],
            project=data["project"],
            branch=data["branch"],
            working_dir=data["working_dir"],
            tmux_session=data["tmux_session"],
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
            stopped_at=datetime.fromisoformat(data["stopped_at"]) if data.get("stopped_at") else None,
            dnd_until=datetime.fromisoformat(data["dnd_until"]) if data.get("dnd_until") else None,
            email_thread_id=data.get("email_thread_id")
        )


@dataclass
class PermissionRequest:
    id: str
    type: str  # permission
    status: str  # pending, approved, denied
    session_id: str
    created_at: datetime
    expires_at: datetime
    screen_hash: str
    request: dict  # {tool, command/description, cwd}
    resolved_at: Optional[datetime] = None
    email_thread_id: Optional[str] = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["created_at"] = self.created_at.isoformat() if self.created_at else None
        data["expires_at"] = self.expires_at.isoformat() if self.expires_at else None
        data["resolved_at"] = self.resolved_at.isoformat() if self.resolved_at else None
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "PermissionRequest":
        return cls(
            id=data["id"],
            type=data["type"],
            status=data["status"],
            session_id=data["session_id"],
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else None,
            expires_at=datetime.fromisoformat(data["expires_at"]) if data.get("expires_at") else None,
            screen_hash=data["screen_hash"],
            request=data["request"],
            resolved_at=datetime.fromisoformat(data["resolved_at"]) if data.get("resolved_at") else None,
            email_thread_id=data.get("email_thread_id")
        )

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) > self.expires_at

    def is_pending(self) -> bool:
        return self.status == "pending" and not self.is_expired()
