# Remote Mode AskUserQuestion Solution Design

**Date**: 2026-02-18
**Status**: Pending Implementation
**Related**: TODO.md - 多选项邮件命令支持

## Background

When using superpowers skills (like brainstorming) in remote mode, the AI may use the AskUserQuestion tool which presents a UI selection interface. This doesn't work when the user is away from the terminal.

## Research Findings

### Three Different Systems

1. **Permission Requests**
   - Triggered when AI wants to use tools (Bash, Write, etc.)
   - Has hook mechanism (Notification hook)
   - Can be batched and sent via email ✅

2. **AskUserQuestion Tool**
   - Claude Code internal tool for structured questions
   - Shows UI with selectable options
   - Can be intercepted via PreToolUse hook

3. **Conversational Questions**
   - Pure text output from AI
   - No hook mechanism
   - Cannot be intercepted ❌

### Superpowers Behavior

Superpowers skills (brainstorming, writing-plans, etc.) use a mix:
- AskUserQuestion tool → Shows selection UI
- Conversational text → Just outputs text questions

The skill documentation says "prefer multiple choice questions" but doesn't mandate using the AskUserQuestion tool.

## Solution: Dual-Layer Protection

We implement two layers of protection:

### Layer 1: Skill-Level Guidance (Primary)

Add guidance in Remote Control skills to instruct AI not to use AskUserQuestion.

**Location**: `claude-remote-control-init/SKILL.md`

```markdown
## Remote Mode Q&A Guidelines

When presence is `away`:

### ⚠️ Do NOT Use AskUserQuestion Tool

The AskUserQuestion tool requires user interaction at the terminal. In remote mode, it cannot be used.

### ✅ Use Email Tool Instead

When you need user selection, use `mcp__email-system__ask_user_and_wait`:

```bash
mcp__email-system__ask_user_and_wait(
  question="Please select your preferred option (reply with number):",
  context="I'm designing feature XXX...

1. Option A: Quick implementation (pros... cons...)
2. Option B: Complete implementation (pros... cons...)
3. Need more discussion

Please reply with 1, 2, or 3",
  timeout_minutes=120
)
```

### Integration with Superpowers

When superpowers:brainstorming triggers in remote mode:
- Ignore the "prefer multiple choice" suggestion
- Use email tool for Q&A
- List options as text, ask user to reply with number
```

### Layer 2: PreToolUse Hook (Safety Net)

Block AskUserQuestion tool when user is away, as a safety net in case AI ignores skill guidance.

**Hook Logic**:
1. Detect AskUserQuestion tool call
2. Read presence status from `~/.claude-remote-control/presence.json`
3. If `away`:
   - Block the tool
   - Return error message telling AI to use email instead
4. If `online`:
   - Allow the tool

**Implementation File**: `src/claude_remote_control/hooks/ask_user_question_guard.py`

```python
#!/usr/bin/env python3
"""PreToolUse hook to block AskUserQuestion when user is away."""
import json
import sys
from pathlib import Path

def get_presence() -> str:
    """Get current user presence."""
    presence_file = Path.home() / ".claude-remote-control" / "presence.json"
    if presence_file.exists():
        with open(presence_file) as f:
            data = json.load(f)
            return data.get("mode", "online")
    return "online"

def main():
    try:
        input_data = json.load(sys.stdin)
        tool_name = input_data.get("tool", "")

        # Only intercept AskUserQuestion
        if tool_name != "AskUserQuestion":
            decision = {"hookSpecificOutput": {"decision": {"behavior": "allow"}}}
            print(json.dumps(decision))
            sys.exit(0)

        presence = get_presence()

        if presence == "away":
            # Block and tell AI to use email
            decision = {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "decision": {
                        "behavior": "deny",
                        "message": "User is away. Do NOT use AskUserQuestion. Use mcp__email-system__ask_user_and_wait instead."
                    }
                }
            }
            print(json.dumps(decision))
            sys.exit(0)
        else:
            # User is online, allow the tool
            decision = {"hookSpecificOutput": {"decision": {"behavior": "allow"}}}
            print(json.dumps(decision))
            sys.exit(0)

    except Exception as e:
        # On error, allow the tool to proceed
        decision = {"hookSpecificOutput": {"decision": {"behavior": "allow"}}}
        print(json.dumps(decision))
        sys.exit(0)

if __name__ == "__main__":
    main()
```

**Hook Registration** (in `hooks/install.py`):

```python
{
    "type": "PreToolUse",
    "matchers": [{"toolName": "AskUserQuestion"}],
    "hooks": [{
        "type": "command",
        "command": f"{sys.executable} {hook_path}"
    }]
}
```

## Why Dual-Layer?

| Layer | Purpose | Pros | Cons |
|-------|---------|------|------|
| Skill Guidance | Teach AI correct behavior | AI adapts, better UX | AI might ignore |
| PreToolUse Hook | Enforce blocking | Guaranteed blocking | Hook might not intercept all cases |

Together they provide:
- **Best effort** guidance for good AI behavior
- **Hard enforcement** as fallback

## Implementation Checklist

### Layer 1: Skill Guidance
- [ ] Update `claude-remote-control-init/SKILL.md`
- [ ] Add "Remote Mode Q&A Guidelines" section

### Layer 2: PreToolUse Hook
- [ ] Create `hooks/ask_user_question_guard.py`
- [ ] Update `hooks/install.py` to register the hook
- [ ] Test hook intercepts AskUserQuestion

### Testing
- [ ] Set presence to away
- [ ] Verify AI uses email (skill guidance works)
- [ ] Force AskUserQuestion call, verify blocked (hook works)
- [ ] Set presence to online
- [ ] Verify AskUserQuestion works normally

## Files to Modify/Create

1. `src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md`
2. `src/claude_remote_control/hooks/ask_user_question_guard.py` (new)
3. `src/claude_remote_control/hooks/install.py`
4. `TODO.md`

## Alternative Approaches Considered

### Modify Superpowers Skills
Fork superpowers and add remote-awareness.
- **Pros**: Most integrated solution
- **Cons**: Maintenance burden, breaks compatibility

### Accept Limitation
Document that some superpowers features don't work well remotely.
- **Pros**: Simplest
- **Cons**: Poor user experience

## Notes

- The PreToolUse hook approach assumes AskUserQuestion is exposed as a tool that can be intercepted. This needs verification during implementation.
- If AskUserQuestion cannot be intercepted by PreToolUse, Layer 1 (skill guidance) becomes the only defense.
