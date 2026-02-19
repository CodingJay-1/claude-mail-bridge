def test_skill_teammates_reply_file_exists():
    import os
    from pathlib import Path

    skill_path = Path("src/claude_remote_control/assets/skills/claude-remote-control-teammates-reply/SKILL.md")
    assert skill_path.exists()
