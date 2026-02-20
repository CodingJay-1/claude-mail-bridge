# Claude Remote Control V2 Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add MCP-based email communication channel and presence-driven behavior guidelines to enable tiered human-AI collaboration.

**Architecture:** V2 adds an MCP Server (loaded via Claude Code's MCP config) alongside the existing Daemon. A new presence system allows users to set their availability, which drives dynamic injection of behavior guidelines via session_start hook. The "mail me" handshake enables seamless handoff from Daemon's permission prompts to MCP's email dialogue.

**Tech Stack:** Python 3.9+, Click (CLI), Jinja2 (templates), MCP SDK, IMAP/SMTP (email)

---

## Task 1: Presence State Management Module

**Files:**
- Create: `src/claude_remote_control/presence.py`
- Create: `tests/test_presence.py`

**Step 1: Write the failing test**

```python
# tests/test_presence.py
"""Tests for presence state management."""
import json
import pytest
from pathlib import Path
from datetime import datetime

from claude_remote_control.presence import PresenceManager, PresenceState


class TestPresenceState:
    def test_presence_state_defaults_to_online(self, tmp_path):
        """When no state file exists, presence should default to online."""
        manager = PresenceManager(tmp_path)
        assert manager.get_mode() == "online"

    def test_set_presence_to_away(self, tmp_path):
        """Setting presence to away should persist and be retrievable."""
        manager = PresenceManager(tmp_path)
        manager.set_mode("away")
        assert manager.get_mode() == "away"

    def test_set_presence_to_online(self, tmp_path):
        """Setting presence to online should persist and be retrievable."""
        manager = PresenceManager(tmp_path)
        manager.set_mode("away")
        manager.set_mode("online")
        assert manager.get_mode() == "online"

    def test_persistence_across_instances(self, tmp_path):
        """State should persist across different manager instances."""
        manager1 = PresenceManager(tmp_path)
        manager1.set_mode("away")

        manager2 = PresenceManager(tmp_path)
        assert manager2.get_mode() == "away"

    def test_state_file_format(self, tmp_path):
        """State file should be valid JSON with expected structure."""
        manager = PresenceManager(tmp_path)
        manager.set_mode("away")

        state_file = tmp_path / "presence.json"
        with open(state_file) as f:
            data = json.load(f)

        assert data["mode"] == "away"
        assert "updated_at" in data

    def test_get_state_returns_full_state(self, tmp_path):
        """get_state should return the full state object."""
        manager = PresenceManager(tmp_path)
        manager.set_mode("away")

        state = manager.get_state()
        assert state.mode == "away"
        assert state.updated_at is not None

    def test_invalid_mode_raises_error(self, tmp_path):
        """Setting an invalid mode should raise ValueError."""
        manager = PresenceManager(tmp_path)
        with pytest.raises(ValueError, match="Invalid presence mode"):
            manager.set_mode("invalid")

    def test_custom_state_dir_from_env(self, tmp_path, monkeypatch):
        """State directory should be customizable via environment variable."""
        custom_dir = tmp_path / "custom"
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(custom_dir))

        manager = PresenceManager()
        manager.set_mode("away")

        assert (custom_dir / "presence.json").exists()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_presence.py -v`
Expected: FAIL with "No module named 'claude_remote_control.presence'"

**Step 3: Write minimal implementation**

```python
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
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_presence.py -v`
Expected: PASS (all tests)

**Step 5: Commit**

```bash
git add src/claude_remote_control/presence.py tests/test_presence.py
git commit -m "feat(presence): add presence state management module

- Add PresenceState dataclass for state representation
- Add PresenceManager for reading/writing presence state
- Support CLAUDE_REMOTE_CONTROL_STATE_DIR environment variable
- Default to 'online' when no state file exists"
```

---

## Task 2: Presence CLI Commands

**Files:**
- Modify: `src/claude_remote_control/cli.py:271-279` (after dnd command)
- Modify: `tests/test_cli.py`

**Step 1: Write the failing test**

```python
# Add to tests/test_cli.py

class TestPresenceCLI:
    def test_presence_set_away(self, cli_runner, tmp_path, monkeypatch):
        """Setting presence to away should succeed."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))
        result = cli_runner.invoke(main, ['presence', 'set', 'away'])
        assert result.exit_code == 0
        assert "away" in result.output.lower()

    def test_presence_set_online(self, cli_runner, tmp_path, monkeypatch):
        """Setting presence to online should succeed."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))
        result = cli_runner.invoke(main, ['presence', 'set', 'online'])
        assert result.exit_code == 0
        assert "online" in result.output.lower()

    def test_presence_get(self, cli_runner, tmp_path, monkeypatch):
        """Getting presence should show current mode."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        # Set to away first
        cli_runner.invoke(main, ['presence', 'set', 'away'])

        # Get should show away
        result = cli_runner.invoke(main, ['presence', 'get'])
        assert result.exit_code == 0
        assert "away" in result.output.lower()

    def test_presence_set_invalid(self, cli_runner, tmp_path, monkeypatch):
        """Setting invalid presence mode should fail."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))
        result = cli_runner.invoke(main, ['presence', 'set', 'invalid'])
        assert result.exit_code != 0
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_cli.py::TestPresenceCLI -v`
Expected: FAIL with "No such command: 'presence'"

**Step 3: Write minimal implementation**

```python
# Add to cli.py after the dnd command (around line 280)

@main.group()
def presence():
    """Manage user presence status (online/away)."""
    pass


@presence.command(name='set')
@click.argument('mode', type=click.Choice(['online', 'away']))
def set_presence(mode: str):
    """Set presence mode to 'online' or 'away'."""
    from .presence import PresenceManager

    manager = PresenceManager()
    manager.set_mode(mode)
    click.echo(f"Presence set to: {mode}")


@presence.command(name='get')
def get_presence():
    """Get current presence mode."""
    from .presence import PresenceManager

    manager = PresenceManager()
    mode = manager.get_mode()
    click.echo(f"Current presence: {mode}")
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_cli.py::TestPresenceCLI -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/cli.py tests/test_cli.py
git commit -m "feat(cli): add presence command group

- Add 'presence set <online|away>' command
- Add 'presence get' command
- Integrate with PresenceManager"
```

---

## Task 3: Behavior Guidelines Template

**Files:**
- Create: `src/claude_remote_control/templates/behavior_guidelines.md.j2`
- Create: `tests/test_templates.py`

**Step 1: Write the failing test**

```python
# tests/test_templates.py
"""Tests for Jinja2 templates."""
import pytest
from pathlib import Path

from claude_remote_control.templates import render_behavior_guidelines


class TestBehaviorGuidelinesTemplate:
    def test_renders_online_mode(self):
        """Online mode should include online-specific guidelines."""
        result = render_behavior_guidelines("online")
        assert "当前用户状态: online" in result
        assert "在线行为准则" in result
        assert "可直接与用户交互" in result

    def test_renders_away_mode(self):
        """Away mode should include away-specific guidelines."""
        result = render_behavior_guidelines("away")
        assert "当前用户状态: away" in result
        assert "离线行为准则" in result
        assert "必须调用 ask_user_and_wait" in result
        assert "禁止在终端等待" in result

    def test_includes_universal_guidelines(self):
        """All modes should include universal guidelines."""
        for mode in ["online", "away"]:
            result = render_behavior_guidelines(mode)
            assert "通用准则" in result
            assert "禁止猜测输入" in result

    def test_includes_mail_me_trigger_instruction(self):
        """Away mode should include mail me trigger handling."""
        result = render_behavior_guidelines("away")
        assert "Remote System" in result
        assert "mail me" in result.lower() or "email communication" in result.lower()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_templates.py -v`
Expected: FAIL with "No module named 'claude_remote_control.templates'"

**Step 3: Create template file**

```jinja2
{# src/claude_remote_control/templates/behavior_guidelines.md.j2 #}
# Claude Remote Control V2 行为准则

当前用户状态: {{ presence_mode }}

{% if presence_mode == "away" %}
## 离线行为准则（用户不在终端前）

当用户状态为 `away` 时，你正在远程服务器上运行，用户无法直接在终端看到你的输出或与你交互。

### 必须发邮件的情况
- 涉及逻辑歧义或需要用户决策时
- 完成关键进度节点时
- 遇到错误或阻塞需要用户指导时

### 禁止行为
- **禁止**在终端等待用户输入（不能"干等"）
- **禁止**猜测用户意图或自行做出重要决定

### 邮件触发方式
调用 MCP 工具 `ask_user_and_wait`:
```python
ask_user_and_wait(
    question="你的问题",
    context="背景信息（当前在做什么、为什么需要询问）",
    timeout_minutes=60
)
```

### 特殊唤醒响应
当你在终端看到以下提示时：
```
[Remote System] User requested email communication via "mail me".
Please summarize current context and use ask_user_and_wait to contact user.
```
**第一优先级**调用 `ask_user_and_wait` 联系用户。

{% else %}
## 在线行为准则

用户当前在终端前，可以直接与你交互。

### 交互方式
- 可以在终端直接与用户对话
- 复杂问题仍可选择发邮件（使用 `ask_user_and_wait`）

{% endif %}

## 通用准则

### 系统架构理解
- **Daemon (权限层)**: 处理 `#perm_xxx` 权限审批，需要回复数字（如 `1` 选 Yes）
- **MCP (对话层)**: 处理 `#ticket_xxx` 业务对话，可以自然语言回复

### 禁止事项
- 禁止在未收到权限或用户回复前猜测输入
- 禁止绕过安全机制
```

**Step 4: Create templates module**

```python
# src/claude_remote_control/templates/__init__.py
"""Template rendering for behavior guidelines."""
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape

# Template directory
TEMPLATE_DIR = Path(__file__).parent

# Create Jinja2 environment
env = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    autoescape=select_autoescape(['html', 'xml'])
)


def render_behavior_guidelines(presence_mode: str) -> str:
    """Render behavior guidelines template with given presence mode.

    Args:
        presence_mode: 'online' or 'away'

    Returns:
        Rendered markdown string
    """
    template = env.get_template("behavior_guidelines.md.j2")
    return template.render(presence_mode=presence_mode)
```

**Step 5: Update pyproject.toml to include Jinja2**

```toml
# Add to dependencies in pyproject.toml
dependencies = [
    "click>=8.0",
    "jinja2>=3.0",
]
```

**Step 6: Run test to verify it passes**

Run: `pytest tests/test_templates.py -v`
Expected: PASS

**Step 7: Commit**

```bash
git add src/claude_remote_control/templates/ tests/test_templates.py pyproject.toml
git commit -m "feat(templates): add behavior guidelines Jinja2 template

- Add behavior_guidelines.md.j2 with online/away modes
- Add templates module with render_behavior_guidelines function
- Add jinja2 dependency to pyproject.toml"
```

---

## Task 4: Update Session Start Hook

**Files:**
- Modify: `src/claude_remote_control/hooks/session_start.py`
- Modify: `tests/test_cli.py` or create `tests/test_hooks.py`

**Step 1: Write the failing test**

```python
# Add to tests/test_hooks.py (new file)
"""Tests for Claude Code hooks."""
import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from claude_remote_control.hooks.session_start import main


class TestSessionStartHook:
    def test_outputs_behavior_guidelines_when_away(self, tmp_path, monkeypatch, capsys):
        """When presence is away, hook should output behavior guidelines."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        # Create presence state file
        import json
        from datetime import datetime, timezone
        presence_file = tmp_path / "presence.json"
        with open(presence_file, 'w') as f:
            json.dump({
                "mode": "away",
                "updated_at": datetime.now(timezone.utc).isoformat()
            }, f)

        # Mock stdin with valid hook input
        hook_input = {
            "session_id": "test-session",
            "transcript_path": "/tmp/test.json"
        }

        with patch('sys.stdin', new=MagicMock()):
            with patch('json.load', return_value=hook_input):
                with patch('sys.exit'):
                    main()

        captured = capsys.readouterr()
        # Should include behavior guidelines
        assert "行为准则" in captured.out or "behavior" in captured.out.lower()

    def test_outputs_behavior_guidelines_when_online(self, tmp_path, monkeypatch, capsys):
        """When presence is online, hook should output behavior guidelines."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        # Create presence state file
        import json
        from datetime import datetime, timezone
        presence_file = tmp_path / "presence.json"
        with open(presence_file, 'w') as f:
            json.dump({
                "mode": "online",
                "updated_at": datetime.now(timezone.utc).isoformat()
            }, f)

        hook_input = {
            "session_id": "test-session",
            "transcript_path": "/tmp/test.json"
        }

        with patch('sys.stdin', new=MagicMock()):
            with patch('json.load', return_value=hook_input):
                with patch('sys.exit'):
                    main()

        captured = capsys.readouterr()
        assert "行为准则" in captured.out or "behavior" in captured.out.lower()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_hooks.py -v`
Expected: FAIL (behavior guidelines not output)

**Step 3: Modify session_start.py**

```python
# Add import at top of src/claude_remote_control/hooks/session_start.py
from claude_remote_control.presence import PresenceManager
from claude_remote_control.templates import render_behavior_guidelines

# Add after the session notification is sent (around line 105, before sys.exit(0))
def main():
    # ... existing code ...

    except Exception as e:
        print(f"Warning: Failed to send session notification: {e}", file=sys.stderr)

    # V2: Output behavior guidelines based on presence
    try:
        presence_manager = PresenceManager()
        presence_mode = presence_manager.get_mode()
        guidelines = render_behavior_guidelines(presence_mode)
        print(guidelines)  # Output to stdout for Claude to receive
    except Exception as e:
        print(f"Warning: Failed to load behavior guidelines: {e}", file=sys.stderr)

    # Always exit 0 to not block Claude
    sys.exit(0)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_hooks.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/hooks/session_start.py tests/test_hooks.py
git commit -m "feat(hooks): inject behavior guidelines in session_start

- Read presence mode from PresenceManager
- Render and output behavior guidelines to stdout
- Claude receives guidelines at session start"
```

---

## Task 5: MCP Server - ask_user_and_wait Tool

**Files:**
- Create: `src/claude_remote_control/mcp_server.py`
- Create: `tests/test_mcp_server.py`

**Step 1: Write the failing test**

```python
# tests/test_mcp_server.py
"""Tests for MCP Server tools."""
import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock

from claude_remote_control.mcp_server import (
    AskUserAndWaitTool,
    TicketGenerator,
    EmailFormatter
)


class TestTicketGenerator:
    def test_generates_unique_ticket_ids(self):
        """Ticket IDs should be unique."""
        gen = TicketGenerator()
        id1 = gen.generate()
        id2 = gen.generate()
        assert id1 != id2
        assert id1.startswith("ticket_")

    def test_ticket_format(self):
        """Ticket ID should have correct format."""
        gen = TicketGenerator()
        ticket_id = gen.generate()
        assert ticket_id.startswith("ticket_")
        # Should have 8 character hex suffix
        parts = ticket_id.split("_")
        assert len(parts) == 2
        assert len(parts[1]) == 8


class TestEmailFormatter:
    def test_format_subject_includes_ticket(self):
        """Email subject should include ticket ID."""
        formatter = EmailFormatter(
            machine_name="test-machine",
            tmux_session="test-session"
        )
        subject = formatter.format_subject("ticket_abc123", "Question")
        assert "[Claude Remote Control]" in subject
        assert "[test-machine]" in subject
        assert "[tmux: test-session]" in subject
        assert "#ticket_abc123" in subject

    def test_format_body_includes_context(self):
        """Email body should include context and question."""
        formatter = EmailFormatter(
            machine_name="test-machine",
            tmux_session="test-session"
        )
        body = formatter.format_body(
            question="Should I proceed?",
            context="I'm about to delete a file"
        )
        assert "背景" in body or "Context" in body
        assert "I'm about to delete a file" in body
        assert "Should I proceed?" in body


class TestAskUserAndWaitTool:
    def test_tool_definition(self):
        """Tool should have correct MCP definition."""
        tool = AskUserAndWaitTool()
        definition = tool.get_definition()

        assert definition["name"] == "ask_user_and_wait"
        assert "question" in definition["inputSchema"]["properties"]
        assert "context" in definition["inputSchema"]["properties"]
        assert "timeout_minutes" in definition["inputSchema"]["properties"]

    def test_requires_tmux_environment(self, monkeypatch):
        """Tool should fail if not running in tmux."""
        monkeypatch.delenv("TMUX", raising=False)

        tool = AskUserAndWaitTool()
        result = tool.validate_environment()

        assert result is False or "tmux" in str(result).lower()

    def test_runs_in_tmux_environment(self, monkeypatch):
        """Tool should succeed if running in tmux."""
        monkeypatch.setenv("TMUX", "/tmp/tmux-1000/default,12345,0")

        tool = AskUserAndWaitTool()
        result = tool.validate_environment()

        assert result is True
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_mcp_server.py -v`
Expected: FAIL with "No module named 'claude_remote_control.mcp_server'"

**Step 3: Write minimal implementation**

```python
# src/claude_remote_control/mcp_server.py
"""MCP Server tools for Claude Remote Control V2."""
import os
import uuid
import time
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional
from pathlib import Path

from .config import load_config, get_config_path
from .email_service import EmailSender, EmailReceiver
from .tmux_controller import TmuxController


class TicketGenerator:
    """Generates unique ticket IDs for email threads."""

    def generate(self) -> str:
        """Generate a new ticket ID."""
        return f"ticket_{uuid.uuid4().hex[:8]}"


@dataclass
class EmailFormatter:
    """Formats emails for MCP communication."""
    machine_name: str
    tmux_session: str

    def format_subject(self, ticket_id: str, title: str = "Question") -> str:
        """Format email subject with machine name, tmux session, and ticket ID."""
        return f"[Claude Remote Control] [{self.machine_name}] [tmux: {self.tmux_session}] {title} #{ticket_id}"

    def format_body(self, question: str, context: Optional[str] = None) -> str:
        """Format email body with context and question."""
        parts = []

        if context:
            parts.append("## 背景")
            parts.append(context)
            parts.append("")

        parts.append("## 问题")
        parts.append(question)
        parts.append("")
        parts.append("---")
        parts.append("请直接回复此邮件，系统会自动将您的回复传递给 Claude。")

        return "\n".join(parts)


class AskUserAndWaitTool:
    """MCP tool for asking user questions via email and waiting for reply."""

    def __init__(self):
        self.ticket_generator = TicketGenerator()

    def get_definition(self) -> dict:
        """Return MCP tool definition."""
        return {
            "name": "ask_user_and_wait",
            "description": "Send an email to the user with a question and wait for their reply. Use this when you need user input and they are not available at the terminal.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "The question to ask the user"
                    },
                    "context": {
                        "type": "string",
                        "description": "Background context explaining why you're asking"
                    },
                    "timeout_minutes": {
                        "type": "integer",
                        "description": "Maximum time to wait for reply (default: 60)",
                        "default": 60
                    }
                },
                "required": ["question"]
            }
        }

    def validate_environment(self) -> bool:
        """Check if running in a tmux session."""
        return bool(os.environ.get("TMUX"))

    def execute(
        self,
        question: str,
        context: Optional[str] = None,
        timeout_minutes: int = 60
    ) -> str:
        """Execute the tool: send email and wait for reply.

        Args:
            question: The question to ask
            context: Background context
            timeout_minutes: Maximum wait time

        Returns:
            User's reply content

        Raises:
            RuntimeError: If not in tmux or config missing
            TimeoutError: If no reply within timeout
        """
        # Validate environment
        if not self.validate_environment():
            raise RuntimeError(
                "ask_user_and_wait can only be used in tmux sessions. "
                "Please start Claude Code in a tmux session to use remote control features."
            )

        # Load config
        config_path = get_config_path()
        if not config_path.exists():
            raise RuntimeError(
                "Claude Remote Control not configured. "
                "Run 'claude-remote-control setup' first."
            )

        config = load_config(config_path)
        tmux = TmuxController()

        # Generate ticket
        ticket_id = self.ticket_generator.generate()

        # Format email
        formatter = EmailFormatter(
            machine_name=config.machine_name or "unknown",
            tmux_session=tmux.get_current_session() or "unknown"
        )

        subject = formatter.format_subject(ticket_id)
        body = formatter.format_body(question, context)

        # Send email
        sender = EmailSender(config.email)
        sender.send_email(
            to=config.receiver_email,
            subject=subject,
            body=body
        )

        # Wait for reply
        receiver = EmailReceiver(config.email)
        start_time = time.time()
        timeout_seconds = timeout_minutes * 60

        while time.time() - start_time < timeout_seconds:
            replies = receiver.fetch_unread_replies()

            for reply in replies:
                # Check if this is a reply to our ticket
                subject = reply.get("subject", "")
                if f"#{ticket_id}" in subject or ticket_id in subject:
                    return reply.get("body", "")

            time.sleep(10)  # Poll every 10 seconds

        raise TimeoutError(
            f"No reply received within {timeout_minutes} minutes for ticket {ticket_id}"
        )


# MCP Server entry point (for Claude Code MCP config)
def create_server():
    """Create MCP server with all tools."""
    # This would be called by Claude Code's MCP integration
    # For now, we expose the tool class directly
    return [AskUserAndWaitTool()]
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_mcp_server.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/claude_remote_control/mcp_server.py tests/test_mcp_server.py
git commit -m "feat(mcp): add ask_user_and_wait MCP tool

- Add TicketGenerator for unique ticket IDs
- Add EmailFormatter for consistent email format
- Add AskUserAndWaitTool with tmux environment validation
- Tool sends email and polls for reply with configurable timeout"
```

---

## Task 6: Add V2 CLI Alias for Development

**Files:**
- Modify: `pyproject.toml`

**Step 1: Add v2 alias to pyproject.toml**

```toml
# Modify pyproject.toml
[project.scripts]
claude-remote-control = "claude_remote_control.cli:main"
claude-remote-control-v2 = "claude_remote_control.cli:main"  # V2 development alias
```

**Step 2: Commit**

```bash
git add pyproject.toml
git commit -m "chore: add claude-remote-control-v2 alias for development

Development alias to avoid conflicting with production V1 installation.
Will be removed after V2 is stable."
```

---

## Task 7: Integration Test

**Files:**
- Create: `tests/test_integration_v2.py`

**Step 1: Write integration test**

```python
# tests/test_integration_v2.py
"""Integration tests for V2 tiered collaboration."""
import pytest
import json
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

from claude_remote_control.presence import PresenceManager
from claude_remote_control.templates import render_behavior_guidelines
from claude_remote_control.mcp_server import AskUserAndWaitTool


class TestV2Integration:
    """End-to-end tests for V2 features."""

    def test_presence_to_guidelines_flow(self, tmp_path, monkeypatch):
        """Presence change should reflect in rendered guidelines."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        manager = PresenceManager(tmp_path)

        # Set to away
        manager.set_mode("away")
        guidelines = render_behavior_guidelines(manager.get_mode())
        assert "离线行为准则" in guidelines
        assert "ask_user_and_wait" in guidelines

        # Set to online
        manager.set_mode("online")
        guidelines = render_behavior_guidelines(manager.get_mode())
        assert "在线行为准则" in guidelines

    def test_mcp_tool_respects_tmux_check(self, monkeypatch):
        """MCP tool should only work in tmux."""
        tool = AskUserAndWaitTool()

        # Without tmux
        monkeypatch.delenv("TMUX", raising=False)
        assert tool.validate_environment() is False

        # With tmux
        monkeypatch.setenv("TMUX", "/tmp/tmux-1000/default,12345,0")
        assert tool.validate_environment() is True

    def test_full_presence_workflow(self, tmp_path, monkeypatch):
        """Test complete presence management workflow."""
        monkeypatch.setenv("CLAUDE_REMOTE_CONTROL_STATE_DIR", str(tmp_path))

        manager = PresenceManager()

        # Default should be online
        assert manager.get_mode() == "online"

        # User goes away
        manager.set_mode("away")
        state = manager.get_state()
        assert state.mode == "away"
        assert state.updated_at is not None

        # Guidelines should reflect away mode
        guidelines = render_behavior_guidelines("away")
        assert "必须" in guidelines  # Strong language for requirements

        # User comes back
        manager.set_mode("online")
        assert manager.get_mode() == "online"
```

**Step 2: Run test**

Run: `pytest tests/test_integration_v2.py -v`
Expected: PASS

**Step 3: Commit**

```bash
git add tests/test_integration_v2.py
git commit -m "test(integration): add V2 tiered collaboration integration tests

- Test presence to guidelines flow
- Test MCP tool tmux environment check
- Test full presence management workflow"
```

---

## Task 8: Run Full Test Suite

**Step 1: Run all tests**

Run: `pytest tests/ -v`
Expected: All tests PASS

**Step 2: Install and verify CLI**

Run: `pip install -e . && claude-remote-control-v2 --help`
Expected: Help output showing presence command

**Step 3: Final commit**

```bash
git add -A
git commit -m "feat(v2): complete V2 tiered collaboration implementation

V2 adds MCP-based email communication and presence-driven behavior:

- Presence CLI: 'claude-remote-control-v2 presence set|get'
- Behavior guidelines: injected via session_start hook
- MCP tool: ask_user_and_wait for email dialogue
- Development alias: claude-remote-control-v2

V1 Daemon and V2 MCP run in parallel for safe migration."
```

---

## Summary

| Task | Description | Key Files |
|------|-------------|-----------|
| 1 | Presence state module | `presence.py`, `test_presence.py` |
| 2 | Presence CLI commands | `cli.py`, `test_cli.py` |
| 3 | Behavior guidelines template | `templates/`, `test_templates.py` |
| 4 | Update session_start hook | `hooks/session_start.py`, `test_hooks.py` |
| 5 | MCP ask_user_and_wait tool | `mcp_server.py`, `test_mcp_server.py` |
| 6 | V2 CLI alias | `pyproject.toml` |
| 7 | Integration tests | `test_integration_v2.py` |
| 8 | Full test suite | All tests |
