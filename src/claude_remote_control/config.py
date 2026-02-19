"""Configuration management."""
from dataclasses import dataclass, field
from pathlib import Path
import json


@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    imap_host: str
    imap_port: int
    user: str
    password: str


@dataclass
class Config:
    email: EmailConfig
    receiver_email: str = ""  # User's email address (receives requests, sends commands)
    machine_name: str = ""  # Friendly name for this machine (shown in email subjects)
    poll_interval: int = 30
    log_file: str = "~/.claude-remote-control/logs/daemon.log"
    log_max_size_mb: int = 10
    teammates_mail_list: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        email_data = data["email"]
        email = EmailConfig(
            smtp_host=email_data["smtp_host"],
            smtp_port=email_data["smtp_port"],
            imap_host=email_data["imap_host"],
            imap_port=email_data["imap_port"],
            user=email_data["user"],
            password=email_data["password"]
        )
        return cls(
            email=email,
            receiver_email=data.get("receiver_email", ""),
            machine_name=data.get("machine_name", ""),
            poll_interval=data.get("poll_interval", 30),
            log_file=data.get("log_file", "~/.claude-remote-control/logs/daemon.log"),
            log_max_size_mb=data.get("log_max_size_mb", 10),
            teammates_mail_list=data.get("teammates_mail_list", [])
        )


def get_config_path() -> Path:
    """Return the default config file path."""
    return Path.home() / ".claude-remote-control" / "config.json"


def load_config(path: Path) -> Config:
    with open(path) as f:
        data = json.load(f)
    return Config.from_dict(data)
