#!/usr/bin/env python3
"""Install Claude Code hooks."""
import json
from pathlib import Path


def install_hooks():
    """Install hooks to Claude Code settings."""
    settings_path = Path.home() / ".claude" / "settings.json"
    hooks_dir = Path(__file__).parent.resolve()

    # Load or create settings
    if settings_path.exists():
        with open(settings_path) as f:
            settings = json.load(f)
    else:
        settings = {}

    # Add hooks configuration using new format with matchers
    if "hooks" not in settings:
        settings["hooks"] = {}

    # SessionStart hook (no matcher needed for non-tool events)
    settings["hooks"]["SessionStart"] = [
        {
            "hooks": [
                {
                    "type": "command",
                    "command": str(hooks_dir / "session_start.py")
                }
            ]
        }
    ]

    # PermissionRequest hook (use matcher to specify tools)
    settings["hooks"]["PermissionRequest"] = [
        {
            "matcher": ".*",  # Match all tools (Bash, Edit, Write, etc.)
            "hooks": [
                {
                    "type": "command",
                    "command": str(hooks_dir / "permission_request.py")
                }
            ]
        }
    ]

    # Stop hook - outputs prompt for Claude to decide whether to email
    settings["hooks"]["Stop"] = [
        {
            "hooks": [
                {
                    "type": "command",
                    "command": str(hooks_dir / "stop.py")
                }
            ]
        }
    ]

    # Save settings
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    with open(settings_path, 'w') as f:
        json.dump(settings, f, indent=2)

    print(f"Hooks installed to {settings_path}")
    return settings_path


if __name__ == "__main__":
    install_hooks()
