"""Configuration management."""
from dataclasses import dataclass, field
from pathlib import Path
import json
import os
from typing import Union


@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    imap_host: str
    imap_port: int
    user: str

    @property
    def password(self) -> str:
        """Get password from environment variable.

        Raises:
            ValueError: If CRC_SMTP_PASSWORD environment variable is not set
        """
        password = os.environ.get('CRC_SMTP_PASSWORD')
        if not password:
            raise ValueError(
                "CRC_SMTP_PASSWORD environment variable is not set. "
                "Please set it in your shell: export CRC_SMTP_PASSWORD='your_password'"
            )
        return password


@dataclass
class Config:
    email: EmailConfig
    receiver_email: str = ""  # User's email address (receives requests, sends commands)
    receiver_alias: str = ""  # User's friendly name/alias for display purposes (e.g., in emails to teammates)
    machine_name: str = ""  # Friendly name for this machine (shown in email subjects)
    poll_interval: int = 30
    log_file: str = "~/.claude-remote-control/logs/daemon.log"
    log_max_size_mb: int = 10
    # Each teammate can be:
    # - str (email only, for backward compatibility)
    # - dict with {"email": str, "alias": str}
    teammates_mail_list: list[Union[str, dict]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        # Support both "crc_email" (new) and "email" (legacy) keys
        email_data = data.get("crc_email") or data["email"]
        email = EmailConfig(
            smtp_host=email_data["smtp_host"],
            smtp_port=email_data["smtp_port"],
            imap_host=email_data["imap_host"],
            imap_port=email_data["imap_port"],
            user=email_data["user"]
        )
        return cls(
            email=email,
            receiver_email=data.get("receiver_email", ""),
            receiver_alias=data.get("receiver_alias", ""),
            machine_name=data.get("machine_name", ""),
            poll_interval=data.get("poll_interval", 30),
            log_file=data.get("log_file", "~/.claude-remote-control/logs/daemon.log"),
            log_max_size_mb=data.get("log_max_size_mb", 10),
            teammates_mail_list=data.get("teammates_mail_list", [])
        )

    def get_teammate_email(self, identifier: str) -> str:
        """Get teammate email by email or alias.

        Args:
            identifier: Email address or alias

        Returns:
            Email address if found

        Raises:
            ValueError: If not found
        """
        for item in self.teammates_mail_list:
            if isinstance(item, str):
                if item == identifier:
                    return item
            elif isinstance(item, dict):
                if item.get("email") == identifier or item.get("alias") == identifier:
                    return item.get("email")

        raise ValueError(f"Teammate '{identifier}' not found in list")

    def is_teammate_email_exists(self, email: str) -> bool:
        """Check if email already exists in teammates list."""
        for item in self.teammates_mail_list:
            if isinstance(item, str):
                if item == email:
                    return True
            elif isinstance(item, dict):
                if item.get("email") == email:
                    return True
        return False

    def is_teammate_alias_exists(self, alias: str) -> bool:
        """Check if alias already exists in teammates list."""
        for item in self.teammates_mail_list:
            if isinstance(item, dict):
                if item.get("alias") == alias:
                    return True
        return False


def get_config_path() -> Path:
    """Return the default config file path."""
    return Path.home() / ".claude-remote-control" / "config.json"


def load_config(path: Path) -> Config:
    with open(path) as f:
        data = json.load(f)
    return Config.from_dict(data)
