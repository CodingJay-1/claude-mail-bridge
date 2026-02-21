# Do-Not-Disturb (DND) Mode Implementation Plan

## Overview

Implement a four-mode do-not-disturb system that allows AI to control permission request behavior during sessions.

## Four Modes

| Mode | dnd_mode | dnd_until | Behavior |
|------|----------|-----------|----------|
| **Off** | "off" | None | Permission requests send email notification |
| **On** | "on" | None | Permission hook does nothing (silent block) |
| **Fixed** | "fixed" | timestamp | Silent block until timeout, then auto-switch to "off" (no notification) |
| **Auto** | "auto" | None | Follow presence: online=silent, away=notification |

## Important Usage Constraint

⚠️ **CRITICAL:** The `set_dnd_mode` tool:
- **MUST** only be invoked when the user explicitly specifies it
- **MUST NOT** be invoked based on AI's guess or assumption
- User must clearly state "enable DND mode" or similar to trigger this tool |

## Files to Modify / Delete

### 0. Cleanup - Remove Old DND Code

**Delete:**
- `src/claude_remote_control/cli.py` - Remove `dnd` command (lines ~507-514)
- `tests/test_cli.py` - Remove old DND tests (test_dnd_command_exists, test_dnd_off_command, test_dnd_with_duration)

**Update:**
- `src/claude_remote_control/hooks/session_start.py` - Remove invalid DND check (lines 99-103)
- `src/claude_remote_control/hooks/permission_request.py` - Remove old DND logic (lines 280-290)

### 1. Add New DND Code

### 1. src/claude_remote_control/state.py

**Add `dnd_mode` field to Session class:**

```python
@dataclass
class Session:
    ...
    dnd_mode: str = "off"  # "off", "on", "fixed", "auto"
    dnd_until: Optional[datetime] = None  # Only valid for "fixed" mode
```

**Update to_dict() and from_dict()** to include `dnd_mode`.

### 2. src/claude_remote_control/assets/mcps/presence_system/mcp.py

**Add `set_dnd_mode` MCP tool:**

```python
@mcp.tool
def set_dnd_mode(
    mode: str,
    duration_minutes: int = None,
    _init_skill_invoked: bool = False
) -> str:
    """Set do-not-disturb mode for current session.

    ⚠️ REQUIRED PARAMETERS:
        _init_skill_invoked: bool - MUST be True when called from FastMCP

    Args:
        mode: "off" (disable), "on" (permanent), "fixed" (timed), "auto" (follow presence)
        duration_minutes: Duration in minutes (required when mode="fixed")
        _init_skill_invoked: Flag indicating if init skill was invoked

    Returns:
        Confirmation message

    Raises:
        RuntimeError: If _init_skill_invoked is False
        ValueError: If mode is invalid or duration_minutes missing for "fixed" mode

    ⚠️ CRITICAL: This tool REQUIRES /claude-remote-control-init to be invoked first."""
    if not _init_skill_invoked:
        raise RuntimeError("This tool REQUIRES /claude-remote-control-init to be invoked first.")

    if mode not in ("off", "on", "fixed", "auto"):
        raise ValueError(f"Invalid mode: {mode}. Must be 'off', 'on', 'fixed', or 'auto'.")

    if mode == "fixed" and duration_minutes is None:
        raise ValueError("duration_minutes is required when mode='fixed'.")

    # Load current session
    # Need to find current session - how?
    # Option 1: Pass session_id as parameter
    # Option 2: Store session_id in environment variable from hook
    # Option 3: Use latest session for current tmux

    # For now, implement with session_id parameter
    session_id = ...  # TBD: how to get current session_id

    state_manager = StateManager(Path.home() / ".claude-remote-control")
    session = state_manager.load_session(session_id)

    if not session:
        raise RuntimeError(f"Session {session_id} not found.")

    # Update session
    if mode == "fixed":
        dnd_until = datetime.now(timezone.utc) + timedelta(minutes=duration_minutes)
        session.dnd_mode = mode
        session.dnd_until = dnd_until
    else:
        session.dnd_mode = mode
        session.dnd_until = None

    state_manager.save_session(session)
    return f"DND mode set to {mode}"
```

**Open question:** How to get current session_id in MCP tool?
- Option A: Add `session_id` parameter to tool
- Option B: Store session_id in environment variable from permission_request hook
- Option C: Use latest session for current tmux session

### 3. src/claude_remote_control/hooks/permission_request.py

**Update DND check logic (around line 280-290):**

```python
# Check DND mode
logger.info("Checking DND mode...")
session = state_manager.load_session(session_id)

# Determine if DND is active
dnd_active = False

if session:
    if session.dnd_mode == "on":
        dnd_active = True
    elif session.dnd_mode == "fixed":
        if session.dnd_until and datetime.now(timezone.utc) < session.dnd_until:
            dnd_active = True
        else:
            # Fixed mode expired, auto-switch to "off"
            if session.dnd_until and datetime.now(timezone.utc) >= session.dnd_until:
                logger.info(f"Fixed DND mode expired, switching to 'off'")
                session.dnd_mode = "off"
                session.dnd_until = None
                state_manager.save_session(session)
    elif session.dnd_mode == "auto":
        # Read presence
        presence_file = Path.home() / ".claude-remote-control" / "presence.json"
        presence = "online"  # default
        if presence_file.exists():
            try:
                with open(presence_file) as f:
                    data = json.load(f)
                    presence = data.get("mode", "online")
            except Exception as e:
                logger.warning(f"Failed to read presence file: {e}")
        dnd_active = (presence == "online")

if dnd_active:
    logger.info("DND mode active, not sending email")
    print("Do-not-disturb mode active, not sending email notification", file=sys.stderr)
    state_manager.save_request(request)
    # Exit without approve/deny, let terminal handle
    sys.exit(0)
else:
    logger.info("DND mode not active, proceeding with email notification")
```

### 4. src/claude_remote_control/hooks/session_start.py

**Remove invalid DND check (lines 99-103):**

Current code checks `session.dnd_before` on newly created session (always None), which is ineffective.

Delete the check block since new sessions default to `dnd_mode="off"`.

### 5. CLI (Deprecated)

Remove any DND-related CLI commands (if any exist).

## Open Questions

### Q1: How to get current session_id in MCP tool?

**DECISION: Option C - Auto-detect current session by tmux_session_id**

**Implementation:**
```python
def _get_current_session_id() -> Optional[str]:
    tmux = TmuxController()
    tmux_session_id = tmux.get_current_session_id()  # e.g., "$35"

    state_manager = StateManager(Path.home() / ".claude-remote-control")
    session = state_manager.find_active_session_by_tmux(tmux_session_id)

    return session.id  # Returns "session_xxx" format
```

**Rationale:**
- Automatic, AI doesn't need to know session_id
- Precise match by tmux_session_id, no risk of wrong session even with multiple sessions
- Returns consistent `session_xxx` format used throughout the project

## Implementation Order

1. [ ] Cleanup - Remove old DND code
   - [ ] Remove `dnd` command from `src/claude_remote_control/cli.py`
   - [ ] Remove DND tests from `tests/test_cli.py`
   - [ ] Remove invalid DND check from `src/claude_remote_control/hooks/session_start.py` (lines 99-103)
   - [ ] Remove old DND logic from `src/claude_remote_control/hooks/permission_request.py` (lines 280-290)

2. [ ] Update `src/claude_remote_control/state.py`
   - [ ] Add `dnd_mode` field to Session class
   - [ ] Update `to_dict()` to include `dnd_mode`
   - [ ] Update `from_dict()` to load `dnd_mode`

3. [ ] Update `src/claude_remote_control/assets/mcps/presence_system/mcp.py`
   - [ ] Add `set_dnd_mode` MCP tool with auto session_id detection
   - [ ] Import necessary modules (StateManager, TmuxController)

4. [ ] Update `src/claude_remote_control/hooks/permission_request.py`
   - [ ] Implement new DND logic with 4 modes
   - [ ] Auto-switch "fixed" to "off" when expired

5. [ ] Add new tests
   - [ ] Test "off" mode - requests send email
   - [ ] Test "on" mode - requests do nothing
   - [ ] Test "fixed" mode - silent until timeout, then auto-switch
   - [ ] Test "auto" mode - silent when online, email when away
   - [ ] Test new sessions default to "off"

6. [ ] Update documentation
   - [ ] Update SKILL.md to mention DND tool with usage constraint
   - [ ] Update docs/designs/ if needed

## Testing Checklist

- [ ] Mode "off": Permission requests send email
- [ ] Mode "on": Permission requests do nothing
- [ ] Mode "fixed": Requests silent until timeout, then auto-switch to "off"
- [ ] Mode "auto": Requests silent when online, send email when away
- [ ] New sessions default to "off"
