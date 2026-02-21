# Migration Guide to v0.4.0

## What Changed?

v0.4.0 removes the project-level whitelist mechanism and aligns with Claude Code's native `autoApproveTools` configuration.

## Breaking Changes

- `whitelist.py` and `user_whitelist.json` are no longer used
- Tools that were previously auto-approved by the whitelist now require configuration in Claude Code settings
- The whitelist check in `permission_request.py` has been removed
- All requests now go through the normal approval flow

## Migration Steps

### 1. Delete old whitelist file

```bash
rm ~/.claude-remote-control/user_whitelist.json
```

### 2. Configure Claude Code native autoApproveTools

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

### 3. Test the configuration

Run a command that uses an auto-approved tool (e.g., `Read` tool) to verify it works without prompting:

```bash
# This should work without email approval
claude remote "Read a file to test auto-approval"
```

You should see the command execute immediately without waiting for email approval.

## Dangerous Commands

Dangerous commands are now detected and marked with a warning in permission request emails:

```
🔒 [CRC] [machine] [tmux: session] Permission Request #xxx Note: ⚠️ High Risk
```

### Detected Dangerous Patterns

The following command patterns are detected as dangerous:

- `rm -rf /` - Recursive force delete from root directory
- `rm -rf ~` - Recursive force delete from home directory
- `> /dev/` - Redirecting output to `/dev/` (can hide output or write to devices)
- `mkfs` - Filesystem formatting commands (e.g., `mkfs.ext4`, `mkfs.xfs`)
- `dd if=` - `dd` command with input file specification (can write directly to devices)

These commands still go through the normal approval process - the warning is just for your awareness.

## How It Works

1. **Permission Flow:** When Claude Code triggers a tool, the `permission_request.py` hook checks if the command is dangerous
2. **Email Warning:** If a dangerous command is detected, the email subject includes "Note: ⚠️ High Risk"
3. **Normal Flow:** Safe commands are approved normally without the warning marker

## Troubleshooting

### Commands Still Require Email Approval

If you see commands that should be auto-approved still requiring email approval:

1. Check your `~/.claude/settings.json` for correct `autoApproveTools` configuration
2. Verify the tool name matches exactly (case-sensitive)
3. Restart your Claude Code session if needed

### Danger Warnings Not Appearing

If you don't see the "Note: ⚠️ High Risk" warning for dangerous commands:

1. Verify you're using the updated code (v0.4.0 or later)
2. Check the logs for any errors:
   ```bash
   tail -f ~/.claude-remote-control/logs/hook.log
   ```
3. Ensure the `danger.py` module is correctly installed

## Need Help?

If you encounter issues, please refer to:

- Design document: `docs/plans/2026-02-21-remove-whitelist-design.md`
- Implementation plan: `docs/plans/2026-02-21-remove-whitelist-implementation.md`
- Open an issue on GitHub

## Summary

| Feature | v0.3.x | v0.4.0 |
|---------|--------|---------|
| Auto-approval | Whitelist-based | Claude Code `autoApproveTools` |
| Dangerous warning | No | Yes, in email subject |
| Whitelist file | `user_whitelist.json` | Removed |
| Email flow | All tools approved by whitelist | All tools require approval (unless configured) |
