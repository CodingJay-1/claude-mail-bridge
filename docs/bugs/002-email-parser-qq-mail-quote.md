# Bug: QQ Mail Quote Separator Not Recognized

**Date**: 2026-02-13
**Severity**: High
**Status**: Fixed

## Problem

The `parse_reply_content()` function in `email_parser.py` failed to recognize QQ Mail's quote separator format:

```
------------------ 原始邮件 ------------------
```

This caused the entire quoted content (including the original permission request email) to be included in the parsed content.

## Impact

When a user replies with a simple command like `status`, the parser would also see the content from the quoted original email. If that quoted content happened to contain command keywords like `always`, `approve`, or `deny` (e.g., in Python code snippets), the wrong command would be extracted.

Example:
- User replies: `status`
- Original email contains Python code with `always` variable
- Parser sees: `status\n...always...`
- Result: Command parsed as `always` instead of `status`

## Root Cause

The original code only checked for:
- `line.strip() == '--'`
- `line.strip().startswith('-- ')`

QQ Mail uses `------------------ 原始邮件 ------------------` which didn't match either pattern.

## Fix

Updated `email_parser.py` to recognize:
1. Lines starting with 3 or more dashes: `re.match(r'^-{3,}', stripped)`
2. Lines containing "原始邮件" or "Original Message"

```python
for line in lines:
    stripped = line.strip()
    if stripped == '--' or stripped.startswith('-- ') or re.match(r'^-{3,}', stripped):
        break
    if '原始邮件' in stripped or 'Original Message' in stripped:
        break
```

## Lessons Learned

Email clients use different formats for quoting. When parsing email replies, need to handle:
- Standard signature separator: `--`
- Gmail/Outlook quote headers: `On ... wrote:`
- QQ Mail separator: `------------------ 原始邮件 ------------------`
- Other mail clients may have their own formats
