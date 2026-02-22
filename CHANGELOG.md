# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.0] - 2026-02-21

### Breaking Changes

- Removed project-level whitelist mechanism (`whitelist.py`)
- Users must now use Claude Code's native `autoApproveTools` configuration
- Deleted `~/.claude-remote-control/user_whitelist.json` support
- Removed whitelist check from `permission_request.py` hook - all tools now require approval

### Added

- **Danger command detection module** (`danger.py`): Detects dangerous commands using regex patterns

### Changed

- **Remote Permission Approval**: Approve/deny Claude Code permission requests via email

### Removed

- `WHITELISTED_TOOLS` constant - use Claude Code `autoApproveTools` instead
- `WHITELISTED_COMMANDS` constant - no longer used
- `is_whitelisted()` function - removed

### Fixed

- Fixed IMAP_SSL context parameter error for Python 3.12 compatibility
- Fixed daemon not responding to Ctrl+C (SIGINT) signal
- Fixed Claude Code hooks format to use new matchers schema

---

## [0.3.0] - 2025-02-13

### Breaking Changes

- Renamed package from `claude-remote-control` to `claude-mail-bridge`

### Changed

- **Configuration Format**: Changed configuration key from `crc_email` to `cmb_email`
- **Email Subjects**: Updated permission request email format for renamed project
- **CLI Commands**: All CLI commands now use `claude-mail-bridge` prefix
- **Environment Variable**: `CMB_SMTP_PASSWORD` (was `CRC_SMTP_PASSWORD`)

---

## [0.1.0] - 2026-02-21

### Breaking Changes

- Removed project-level whitelist mechanism (`whitelist.py`)
- Users must now use Claude Code's native `autoApproveTools` configuration

### Changed

- **Configuration Format**: Changed configuration key from `crc_email` to `cmb_email`

---

## [0.5.0] - 2026-02-22

### Breaking Changes

- **Remote Permission Approval**: Approve/deny Claude Code permission requests via email
- **Task Completion Notification**: Receive email notifications when Claude completes tasks
- **Bidirectional Control**: Send new commands to Claude by replying to emails

### Changed

- **Email Subjects**: Permission request emails for dangerous commands now include "Note: ⚠️ High Risk"

---

## [0.1.0] - 2026-02-23

### Added

#### Core Features

- **Remote Permission Approval**: Approve/deny Claude Code permission requests via email
- **Task Completion Notification**: Receive email documents when Claude completes tasks
- **Bidirectional Control**: Send new commands to Claude by replying to emails
- **Status Query**: Query current session status via email
- **Do-Not-Disturb Mode**: Pause email notifications for manual terminal handling

#### Email Commands

- `approve` - Approve latest pending permission request
- `deny` - Deny latest pending permission request
- `status` - Query current session status
- `custom` - Send new command to Claude

#### Configuration Format

```json
{
  "cmb_email": {
    "smtp_host": "smtp.qq.com",
    "smtp_port": 465,
    "imap_host": "imap.qq.com",
    "imap_port": 993,
    "user": "your_email@example.com"
  },
  "receiver_email": "your_personal_email@example.com",
  "receiver_alias": "Your Name",
  "machine_name": "my-machine",
  "poll_interval": 30,
  "teammates_mail_list": [
    {
      "email": "teammate@example.com",
      "alias": "teammate Name"
    }
  ]
}
```

## [0.4.0] - 2026-02-23

### Breaking Changes

- **Configuration Format**: Changed configuration key from `crc_email` to `cmb_email`

---

## [0.5.0] - 2026-02-24

### Added

- **Remote Permission Approval**: Approve/deny Claude Code permission requests via email
- **Task Completion Notification**: Receive email notifications when Claude completes tasks

### Changed

- **Email Subjects**: Permission request emails for dangerous commands now include "Note: ⚠️ High Risk"

---