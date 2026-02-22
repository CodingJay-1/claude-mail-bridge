# Claude Mail Bridge - Development Guide

This document is for developers, covering project architecture, development environment, testing, and contribution guidelines.

## Architecture

### Overall Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Claude Code (tmux/terminal)            │
│                                                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐          │
│  │   Skills    │  │  MCP Tools  │  │   Hooks     │          │
│  │  (Behavior)  │  │ (email/state)  │  (Event hooks)  │          │
│  └─────────────┘  └─────────────┘  └─────────────┘          │
└─────────────────────────────────────────────────────────────┘
                           │
                    Email communication / state files
                           ↓
┌─────────────────────────────────────────────────────────────┐
│                   Daemon (background process)                  │
│  - Listen for email replies, forward to Claude                   │
│  - Periodically clean up expired files                           │
└─────────────────────────────────────────────────────────────┘
                           │
                    Read/write state files
                           ↓
┌─────────────────────────────────────────────────────────────┐
│                 ~/.claude-mail-bridge/                       │
│  - config.json     Configuration file                           │
│  - presence.json   User online status                           │
│  - sessions/       Session state                               │
│  - requests/       Permission requests                          │
│  - logs/           Log files                                 │
└─────────────────────────────────────────────────────────────┘
```

### Core Components

1. **Skills** - Claude's behavior guidelines
   - `claude-mail-bridge-init`: Initial behavior guidelines
   - `claude-mail-bridge-wakeup`: Wakeup response handling
   - `claude-mail-bridge-team_rules`: Team communication rules

2. **MCP Servers** - Model Context Protocol services
   - `presence_system`: User online status management
   - `email_system`: Email communication
   - `team_system`: Team member management

3. **Hooks** - Claude Code event hooks
   - `SessionStart`: Triggered when session starts
   - `PermissionRequest`: Triggered on permission requests
   - `Stop`: Triggered when session ends

4. **Daemon** - Background daemon process
   - Listen to IMAP emails
   - Forward replies to Claude

### Core Design Principles

1. **State-driven** - Claude behaves differently based on user online status
2. **Email-first** - Communicate via email when in away state
3. **Security-first** - Password configured via environment variable, sensitive data not stored

## Project Structure

```
claude-mail-bridge/
├── src/claude_mail_bridge/
│   ├── __init__.py
│   ├── cli.py                    # CLI entry point
│   ├── cli_teammates.py          # teammates subcommand
│   ├── config.py                 # Configuration management
│   ├── daemon.py                 # Daemon process
│   ├── presence.py               # State management
│   ├── state.py                  # Session/request state
│   ├── email_service.py          # Email service
│   ├── email_parser.py           # Email parsing
│   ├── tmux_controller.py        # tmux control
│   ├── danger.py                 # Danger command detection
│   ├── attachment_validator.py   # Attachment validation
│   ├── paths.py                  # Path management
│   ├── constants.py              # Constants definition
│   ├── logging_config.py         # Logging configuration
│   └── hooks/                    # Claude Code hooks
│       ├── install.py
│       ├── session_start.py
│       ├── permission_request.py
│       └── stop.py
├── src/claude_mail_bridge/assets/
│   ├── skills/                   # Claude Code Skills
│   │   ├── claude-mail-bridge-init/
│   │   ├── claude-mail-bridge-wakeup/
│   │   └── claude-mail-bridge-team_rules/
│   └── mcps/                     # MCP Servers
│       ├── presence_system/
│       ├── email_system/
│       └── team_system/
├── tests/                        # Test files
├── docs/                         # Documentation
├── pyproject.toml
└── README.md
```

## Development Environment Setup

### 1. Clone Repository

```bash
git clone https://github.com/your-repo/claude-mail-bridge.git
cd claude-mail-bridge
```

### 2. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
```

### 3. Install Development Dependencies

```bash
pip install -e ".[dev]"
```

### 4. Set Environment Variables

```bash
export CMB_SMTP_PASSWORD='your_smtp_password'
```

### 5. Run Tests

```bash
pytest
```

## Configuration Management

### Configuration File Format

Configuration is saved at `~/.claude-mail-bridge/config.json`:

```json
{
  "cmb_email": {
    "smtp_host": "smtp.qq.com",
    "smtp_port": 465,
    "imap_host": "imap.qq.com",
    "imap_port": 993,
    "user": "your_bot@qq.com"
  },
  "receiver_email": "your_personal@gmail.com",
  "receiver_alias": "Your Name",
  "machine_name": "workstation",
  "teammates_mail_list": []
}
```

**Note**: SMTP password is configured via `CMB_SMTP_PASSWORD` environment variable, not stored in config file.

### Config Class

```python
@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    imap_host: str
    imap_port: int
    user: str

    @property
    def password(self) -> str:
        """Get password from environment variable"""
        return os.environ.get('CMB_SMTP_PASSWORD')

@dataclass
class Config:
    email: EmailConfig
    receiver_email: str = ""
    receiver_alias: str = ""
    machine_name: str = ""
    poll_interval: int = 30
    teammates_mail_list: list = field(default_factory=list)
```

## MCP Servers

### Presence System

User online status management:

```python
# mcp__presence_system__get_presence
# Returns "online" or "away"

# mcp__presence_system__set_presence
# Set "online" or "away"

# mcp__presence_system__set_dnd_mode
# Set do-not-disturb mode: "off", "on", "fixed", "auto"
```

### Email System

Email communication:

```python
# mcp__email_system__mail_user_and_wait
# Send email to user and wait for reply

# mcp__email_system__mail_teammates
# Send email to team members
```

### Team System

Team member management:

```python
# mcp__team_system__add_to_teammates
# mcp__team_system__get_teammates_list
# mcp__team_system__remove_from_teammates
```

## Testing Guide

### Running Tests

```bash
# Run all tests
pytest

# Run specific test
pytest tests/test_danger.py -v

# View coverage
pytest --cov=claude_mail_bridge
```

### Key Tests

- `test_danger.py`: Danger command detection
- `test_email_parser.py`: Email parsing
- `test_integration.py`: Integration tests
- `test_mcp_*.py`: MCP server tests

## Code Standards

### Formatting

```bash
# Format with Black (optional)
black src/ tests/

# Sort imports with isort (optional)
isort src/ tests/
```

### PEP 8

- Use type hints
- Maximum line length 100 characters
- Import order: standard library → third-party → local modules

## Danger Command Detection

Detect dangerous command patterns:

```python
DANGEROUS_COMMANDS = [
    r'rm\s+-rf\s+/',     # Delete from root
    r'rm\s+-rf\s+~',     # Delete from home
    r'>\s*/dev/',        # Redirect to device
    r'mkfs',             # Format
    r'dd\s+if=',         # Disk write
]

def is_dangerous_command(command: str) -> bool:
    ...
```

## Related Resources

- [Claude Code Documentation](https://docs.anthropic.com/claude/docs/claude-code)
- [FastMCP Documentation](https://github.com/jlowin/fastmcp)
- [Click Documentation](https://click.palletsprojects.com/)

## License

MIT License
