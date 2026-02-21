# Release Notes v0.4.0

## Summary

v0.4.0 removes the project-level whitelist mechanism and aligns with Claude Code's native permission configuration. This release also introduces dangerous command detection with visual warnings in permission request emails.

## Breaking Changes

### Whitelist Mechanism Removed

The `whitelist.py` module and `user_whitelist.json` file are no longer used. If you previously relied on the project whitelist for auto-approving tools, you must now configure Claude Code's native `autoApproveTools` setting.

### Migration Required

1. **Delete old whitelist file:**
   ```bash
   rm ~/.claude-remote-control/user_whitelist.json
   ```

2. **Configure Claude Code native autoApproveTools:**

   Edit `~/.claude/settings.json`:
   ```json
   {
     "autoApproveTools": [
       "Read",
       "Glob",
       "Grep"
     ]
   }
   ```

   The `autoApproveTools` setting allows you to specify which tools should be auto-approved without requiring email approval. Common choices include:

- `"Read"` - For reading files
- `"Glob"` - For file pattern matching
- `"Grep"` - For searching file contents
- `"Task"` - For spawning subagent tasks
- `"AskUserQuestion"` - For asking questions (requires online presence check)
- `"Bash"` - For shell commands (use carefully!)
- `"Write"` - For writing files
- `"Edit"` - For editing files
- `"Delete"` - For deleting files

**Important Note:** Do not add dangerous commands like `rm -rf /`, `mkfs`, or `dd` to `autoApproveTools`. These should always require approval.

**Still Require Approval:**
- `"Write"` - Write files
- `"Edit"` - Edit files
- `"Bash"` - Bash commands (except whitelisted commands)
- Any command matching the above dangerous patterns

See the Migration Guide at `docs/migration-to-v0.4.0.md` for complete details.

## New Features

### Dangerous Command Detection

Dangerous commands are now detected and marked with a warning in permission request emails:

```
🔒 [CRC] [machine] [tmux: session] Permission Request #xxx Note: ⚠️ High Risk
```

### Detected Dangerous Patterns

The following command patterns are detected as dangerous:

- `rm -rf /` - Recursive force delete from root directory
- `rm -rf ~` - Recursive force delete from home directory
- `> /dev/` - Redirecting output to `/dev/` devices
- `mkfs` - Filesystem creation commands (e.g., `mkfs.ext4`, `mkfs.xfs`)
- `dd if=` - `dd` command with input file specification (can write directly to devices)

These commands still go through the normal approval process - the warning is just for your awareness.

### How It Works

1. **Permission Flow:** When Claude Code triggers a tool, the `permission_request.py` hook checks if the command is dangerous using `is_dangerous_command()` from the `danger.py` module
2. **Email Warning:** If a dangerous command is detected, the email subject includes "Note: ⚠️ High Risk" marker
3. **Normal Flow:** Safe commands are approved normally without the warning marker

## Technical Changes

### New Module
- **`src/claude_remote_control/danger.py`** - New module for dangerous command detection
  - `is_dangerous_command(command: str) -> bool` function to check if command matches dangerous patterns
  - Uses regex patterns for matching
  - Case-insensitive matching (e.g., `DD IF=` will also be detected)
  - Handles edge cases: empty string, None, non-string inputs
- Regex error handling with logging

### Permission Request Hook Changes
- **Removed** `from claude_remote_control.whitelist import is_whitelisted`
- **Removed** Whitelist check logic block that auto-approved whitelisted tools
- **Added** `from claude_remote_control.danger import is_dangerous_command`
- **Added** Dangerous command detection logic before email sending
- **Updated** Email subject generation to include danger warning when applicable

### Batch Sender Changes
- **Added** `from claude_remote_control.danger import is_dangerous_command`
- **Added** Danger detection for batched requests (if any request in batch is dangerous, add warning to subject)

### Removed Files
- Deleted: `src/claude_remote_control/whitelist.py`
- Deleted: `tests/test_whitelist.py`

### Documentation Updates

- **Added** `docs/migration-to-v0.4.0.md` - Comprehensive migration guide from whitelist to autoApproveTools
- **Updated** `CHANGELOG.md` - v0.4.0 changelog entry with breaking changes and new features
- **Updated** `README.md` - Removed whitelist documentation, added dangerous command detection and autoApproveTools configuration reference
- **Updated** `DEVELOPMENT.md` - Added danger.py module documentation, removed whitelist-related sections

## Questions?

For questions or issues, please refer to:

- Design document: `docs/plans/2026-02-21-remove-whitelist-design.md`
- Implementation plan: `docs/plans/2026-02-21-remove-whitelist-implementation.md`
- Migration guide: `docs/migration-to-v0.4.0.md`

## Migration Summary

| Feature | v0.3.x | v0.4.0 |
|---------|--------|---------|
| Auto-approval | Whitelist-based | Claude Code `autoApproveTools` |
| Email warning | No | Yes, "Note: ⚠️ High Risk" |
| Whitelist file | `user_whitelist.json` | Removed |
| Danger module | No | Yes, `danger.py` |

This release marks a significant architectural change in how permissions are handled for the Claude Remote Control system.
