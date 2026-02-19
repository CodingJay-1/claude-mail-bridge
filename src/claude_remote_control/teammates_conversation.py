"""Teammates conversation state management."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
import json
from typing import Optional


@dataclass
class TeammatesConversation:
    ticket_id: str
    session_id: str
    email_thread_id: str
    sender: str
    created_at: datetime
    replied_at: Optional[datetime] = None
    status: str = "pending"  # pending, replied, expired
    read_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["created_at"] = self.created_at.isoformat() if self.created_at else None
        data["replied_at"] = self.replied_at.isoformat() if self.replied_at else None
        data["read_at"] = self.read_at.isoformat() if self.read_at else None
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "TeammatesConversation":
        return cls(
            ticket_id=data["ticket_id"],
            session_id=data["session_id"],
            email_thread_id=data["email_thread_id"],
            sender=data["sender"],
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else None,
            replied_at=datetime.fromisoformat(data["replied_at"]) if data.get("replied_at") else None,
            status=data.get("status", "pending"),
            read_at=datetime.fromisoformat(data["read_at"]) if data.get("read_at") else None
        )

    def is_replied(self) -> bool:
        return self.replied_at is not None

    def is_read(self) -> bool:
        return self.read_at is not None
