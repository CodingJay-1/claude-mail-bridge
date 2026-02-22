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

    # Ensure hook scripts have execute permissions
    # Setuptools doesn't preserve permissions for package files, so we need to set them here
    hook_scripts = [
        hooks_dir / "session_start.py",
        hooks_dir / "permission_request.py",
        hooks_dir / "stop.py"
    ]
    for script in hook_scripts:
        if script.exists():
            current_mode = script.stat().st_mode
            script.chmod(current_mode | 0o111)  # Add execute for all (user/group/others)
            print(f"  + Set execute permission: {script.name}")

    print(f"Hooks installed to {settings_path}")
    return settings_path


def uninstall_hooks():
    """Uninstall Claude Code hooks from settings."""
    settings_path = Path.home() / ".claude" / "settings.json"
    hooks_dir = Path(__file__).parent.resolve()

    if not settings_path.exists():
        return 0

    # Load settings
    with open(settings_path) as f:
        settings = json.load(f)

    # Remove our hooks
    removed = 0
    hook_names = ["SessionStart", "PermissionRequest", "Stop"]
    for hook_name in hook_names:
        if hook_name in settings.get("hooks", {}):
            # Filter out our hooks
            our_hooks = []
            new_hooks = []
            for hook_config in settings["hooks"][hook_name]:
                command = hook_config.get("hooks", [{}])[0].get("command", "")
                if str(hooks_dir) in command:
                    our_hooks.append(command)
                    removed += 1
                else:
                    new_hooks.append(hook_config)

            if new_hooks:
                settings["hooks"][hook_name] = new_hooks
            else:
                del settings["hooks"][hook_name]

            for hook in our_hooks:
                print(f"  - {hook_name}: {hook}")

    # Save settings
    if "hooks" in settings and not settings["hooks"]:
        del settings["hooks"]

    if settings:
        with open(settings_path, 'w') as f:
            json.dump(settings, f, indent=2)
    else:
        settings_path.unlink()

    if removed > 0:
        print(f"Hooks uninstalled from {settings_path}")
    return removed


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "uninstall":
        uninstall_hooks()
    else:
        install_hooks()
