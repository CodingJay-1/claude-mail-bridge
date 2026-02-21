"""State management for sessions and requests."""
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
import json
from typing import Optional


@dataclass
class DndSettings:
    """DND settings for a tmux session."""
    tmux_session_id: str  # session id (e.g., 0, $35) for internal use
    mode: str  # "off", "on", "fixed", "auto"
    until: Optional[datetime] = None

    def to_dict(self) -> dict:
        data = {
            "tmux_session_id": self.tmux_session_id,
            "mode": self.mode,
        }
        if self.until:
            data["until"] = self.until.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "DndSettings":
        until = None
        if data.get("until"):
            try:
                until = datetime.fromisoformat(data["until"])
            except (ValueError, TypeError):
                until = None
        return cls(
            tmux_session_id=data["tmux_session_id"],
            mode=data.get("mode", "off"),
            until=until
        )


@dataclass
class Session:
    id: str  # session_xxx format for daemon matching
    status: str  # active, waiting_permission, stopped
    project: str
    branch: str
    working_dir: str
    tmux_session: str  # session name for debug
    started_at: datetime  # required, no default
    claude_session_id: Optional[str] = None  # Claude's original session_id (UUID)
    tmux_session_id: Optional[str] = None  # session id (e.g., $35) for internal use
    stopped_at: Optional[datetime] = None
    # Note: DND settings are now stored separately in dnd/{tmux_session_id}.json
    dnd_mode: str = "off"  # deprecated, kept for backward compatibility
    dnd_until: Optional[datetime] = None  # deprecated, kept for backward compatibility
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
            claude_session_id=data.get("claude_session_id"),
            tmux_session_id=data.get("tmux_session_id"),
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
            stopped_at=datetime.fromisoformat(data["stopped_at"]) if data.get("stopped_at") else None,
            dnd_mode=data.get("dnd_mode", "off"),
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
    tmux_session: Optional[str] = None  # session name for debug
    tmux_session_id: Optional[str] = None  # session id for internal use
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
            tmux_session=data.get("tmux_session"),
            tmux_session_id=data.get("tmux_session_id"),
            resolved_at=datetime.fromisoformat(data["resolved_at"]) if data.get("resolved_at") else None,
            email_thread_id=data.get("email_thread_id")
        )

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) > self.expires_at

    def is_pending(self) -> bool:
        return self.status == "pending" and not self.is_expired()


class StateManager:
    """Manages file-based persistence for sessions and requests."""

    def __init__(self, base_path: Path):
        self.base_path = Path(base_path)
        self.sessions_path = self.base_path / "sessions"
        self.requests_path = self.base_path / "requests"
        self.dnd_path = self.base_path / "dnd"
        self._ensure_dirs()

    def _ensure_dirs(self):
        """Ensure storage directories exist."""
        self.sessions_path.mkdir(parents=True, exist_ok=True)
        self.requests_path.mkdir(parents=True, exist_ok=True)
        self.dnd_path.mkdir(parents=True, exist_ok=True)

    def save_session(self, session: Session) -> Path:
        """Save session to file."""
        path = self.sessions_path / f"{session.id}.json"
        with open(path, 'w') as f:
            json.dump(session.to_dict(), f, indent=2)
        return path

    def load_session(self, session_id: str) -> Optional[Session]:
        """Load session from file."""
        path = self.sessions_path / f"{session_id}.json"
        if not path.exists():
            # Try to find session by UUID (Claude's internal session_id)
            for session_file in self.sessions_path.glob("*.json"):
                try:
                    with open(session_file) as f:
                        data = json.load(f)
                    # Match by id field (which could be UUID or session_xxx format)
                    if data.get("id") == session_id:
                        return Session.from_dict(data)
                except Exception:
                    continue
            return None
        with open(path) as f:
            data = json.load(f)
        return Session.from_dict(data)

    def save_request(self, request: PermissionRequest) -> Path:
        """Save permission request to file."""
        path = self.requests_path / f"{request.id}.json"
        with open(path, 'w') as f:
            json.dump(request.to_dict(), f, indent=2)
        return path

    def load_request(self, request_id: str) -> Optional[PermissionRequest]:
        """Load permission request from file."""
        path = self.requests_path / f"{request_id}.json"
        if not path.exists():
            return None
        with open(path) as f:
            data = json.load(f)
        return PermissionRequest.from_dict(data)

    def list_pending_requests(self) -> list[PermissionRequest]:
        """List all pending (not expired) requests."""
        requests = []
        for path in self.requests_path.glob("*.json"):
            req = self.load_request(path.stem)
            if req and req.is_pending():
                requests.append(req)
        return requests

    def find_latest_session_for_tmux(self, tmux_session_id: str) -> Optional[Session]:
        """Find the most recently started session for a tmux (regardless of status).

        This is used to check if a session has been superseded by a newer one.
        """
        sessions = []
        for path in self.sessions_path.glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                if data.get("tmux_session_id") == tmux_session_id:
                    sessions.append(data)
            except Exception:
                continue

        if not sessions:
            return None

        # Sort by started_at descending, return the latest
        sessions.sort(key=lambda x: x.get("started_at", ""), reverse=True)
        return Session.from_dict(sessions[0])

    def find_active_session_by_tmux(self, tmux_session_id: str) -> Optional[Session]:
        """Find the most recent active session for a tmux session."""
        for path in sorted(self.sessions_path.glob("*.json"), reverse=True):
            try:
                with open(path) as f:
                    data = json.load(f)
                if data.get("tmux_session_id") == tmux_session_id and data.get("status") == "active":
                    return Session.from_dict(data)
            except Exception:
                continue
        return None

    def expire_sessions_for_tmux(self, tmux_session_id: str, except_session_id: str) -> int:
        """Mark all active sessions for a tmux as expired except the specified one.

        Returns count of expired sessions.
        """
        count = 0
        for path in self.sessions_path.glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                if (data.get("tmux_session_id") == tmux_session_id and
                    data.get("status") == "active" and
                    data.get("id") != except_session_id):
                    data["status"] = "expired"
                    with open(path, 'w') as f:
                        json.dump(data, f, indent=2)
                    count += 1
            except Exception:
                continue
        return count

    def load_dnd(self, tmux_session_id: str) -> Optional[DndSettings]:
        """Load DND settings for a tmux session by session ID."""
        dnd_file = self.dnd_path / f"{tmux_session_id}.json"
        if not dnd_file.exists():
            return None
        try:
            with open(dnd_file) as f:
                data = json.load(f)
            return DndSettings.from_dict(data)
        except Exception:
            return None

    def save_dnd(self, dnd: DndSettings) -> Path:
        """Save DND settings for a tmux session."""
        dnd_file = self.dnd_path / f"{dnd.tmux_session_id}.json"
        with open(dnd_file, 'w') as f:
            json.dump(dnd.to_dict(), f, indent=2)
        return dnd_file

    def is_dnd_active(self, tmux_session_id: str, presence_mode: str = "online") -> bool:
        """Check if DND mode is currently active for a tmux session.

        Args:
            tmux_session_id: The tmux session ID (e.g., "0", "$35")
            presence_mode: Current user presence mode ("online" or "away")

        Returns:
            True if DND is active, False otherwise
        """
        dnd = self.load_dnd(tmux_session_id)
        if not dnd:
            return False

        if dnd.mode == "on":
            return True
        elif dnd.mode == "fixed":
            return dnd.until is not None and datetime.now(timezone.utc) < dnd.until
        elif dnd.mode == "auto":
            return presence_mode == "online"
        else:  # mode == "off"
            return False

    def cleanup_expired_dnd(self, tmux_session_id: str, except_dnd_settings: Optional[DndSettings] = None) -> None:
        """Clean up expired DND settings for a tmux session.

        If DND mode is "fixed" and expired, remove it.

        Args:
            tmux_session_id: The tmux session ID
            except_dnd_settings: If provided, don't clean up this specific setting
        """
        dnd = self.load_dnd(tmux_session_id)
        if dnd and except_dnd_settings and dnd == except_dnd_settings:
            return

        if dnd and dnd.mode == "fixed" and dnd.until:
            if datetime.now(timezone.utc) >= dnd.until:
                # Fixed mode expired, remove the DND file
                dnd_file = self.dnd_path / f"{tmux_session_id}.json"
                if dnd_file.exists():
                    dnd_file.unlink()
