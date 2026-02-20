# Expiry Mechanism Improvement Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Improve session and permission expiry mechanism with user notifications and automatic cleanup.

**Architecture:** Add expiry time display in emails, implement session invalidation for same tmux, send notification emails for expired/processed requests, auto-dismiss expired permission prompts during mail me.

**Tech Stack:** Python dataclasses, datetime, email templates

---

## Task 1: Add Permission Expiry Constant (6 hours)

**Files:**
- Modify: `src/claude_remote_control/constants.py`
- Modify: `src/claude_remote_control/hooks/permission_request.py:223`

**Step 1: Add constant to constants.py**

Add after line 14:

```python
# Permission expiry
PERMISSION_EXPIRY_HOURS = 6  # Permission request expires after 6 hours
```

**Step 2: Update permission_request.py to use constant**

Change line 223 from:
```python
expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
```
to:
```python
from claude_remote_control.constants import PERMISSION_EXPIRY_HOURS
# ... (at top of file with other imports)

expires_at=datetime.now(timezone.utc) + timedelta(hours=PERMISSION_EXPIRY_HOURS),
```

**Step 3: Verify import exists**

Ensure `permission_request.py` imports from constants. Check line 32-36 has the import block. Add `PERMISSION_EXPIRY_HOURS` to the import.

**Step 4: Commit**

```bash
git add src/claude_remote_control/constants.py src/claude_remote_control/hooks/permission_request.py
git commit -m "feat: extend permission expiry time to 6 hours"
```

---

## Task 2: Display Expiry Time in Permission Emails

**Files:**
- Modify: `src/claude_remote_control/hooks/permission_request.py:357-372`
- Modify: `src/claude_remote_control/batch_sender.py:146-155, 207-215`

**Step 1: Update single request email template in permission_request.py**

Locate the `body` string around line 357. Add expiry time display after the tool details:

```python
    # Calculate expiry display
    expiry_time = request.expires_at.astimezone().strftime('%Y-%m-%d %H:%M:%S')

    body = f"""[CRC] 权限请求 #{request.id}

时间: {request.created_at.strftime('%Y-%m-%d %H:%M:%S')}
工具: {tool}{chr(10) + tool_details if tool_details else ''}
过期时间: {expiry_time}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
当前终端内容（最后 100 行）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{screen_content}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

回复 yes 批准
回复 always 批准并记住选择
回复 no 拒绝
回复 mail me 拒绝并通过邮件与 Claude 沟通
"""
```

**Step 2: Update batch email template (single format) in batch_sender.py**

Locate around line 146. The template needs expiry time for each request. Add after request list:

```python
    # Calculate expiry time (all requests in batch share same expiry)
    expiry_time = requests[0].expires_at.astimezone().strftime('%Y-%m-%d %H:%M:%S') if requests else "N/A"

    body = f"""[CRC] 批量权限请求 #{batch_id}

共 {len(requests)} 个权限请求：

{request_details}

过期时间: {expiry_time}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
当前终端内容（最后 100 行）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{screen_content}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

回复 yes → 批准所有
回复 always → 批准所有并记住选择
回复 no → 拒绝所有
"""
```

**Step 3: Commit**

```bash
git add src/claude_remote_control/hooks/permission_request.py src/claude_remote_control/batch_sender.py
git commit -m "feat: display expiry time in permission emails"
```

---

## Task 3: Add Session Expiry Status Field

**Files:**
- Modify: `src/claude_remote_control/state.py` (Session class)
- Modify: `src/claude_remote_control/hooks/session_start.py`

**Step 1: Add expired status support to Session class**

In `state.py`, the Session class already has status field with values: active, waiting_permission, stopped. Add "expired" as a valid status. No code change needed if we just use the status field.

**Step 2: Add tmux_session_id index for session lookup**

Add method to StateManager to find sessions by tmux_session_id:

```python
def find_active_session_by_tmux(self, tmux_session_id: str) -> Optional[Session]:
    """Find the most recent active session for a tmux session."""
    for path in sorted(self.sessions_path.glob("*.json"), reverse=True):
        try:
            with open(path) as f:
                data = json.load(f)
            if data.get("tmux_session_id") == tmux_session_id and data.get("status") == "active":
                return Session.from_dict(data)
        except Exception:
            continue
    return None

def expire_sessions_for_tmux(self, tmux_session_id: str, except_session_id: str) -> int:
    """Mark all active sessions for a tmux as expired except the specified one.

    Returns count of expired sessions.
    """
    count = 0
    for path in self.sessions_path.glob("*.json"):
        try:
            with open(path) as f:
                data = json.load(f)
            if (data.get("tmux_session_id") == tmux_session_id and
                data.get("status") == "active" and
                data.get("id") != except_session_id):
                data["status"] = "expired"
                with open(path, 'w') as f:
                    json.dump(data, f, indent=2)
                count += 1
        except Exception:
            continue
    return count
```

**Step 3: Update session_start.py to expire old sessions**

Add after session creation (around line 110):

```python
        # Expire any previous active sessions for this tmux
        expired_count = state_manager.expire_sessions_for_tmux(
            session.tmux_session_id,
            session.id
        )
        if expired_count > 0:
            logger.info(f"Expired {expired_count} previous session(s) for tmux {session.tmux_session_id}")
```

**Step 4: Commit**

```bash
git add src/claude_remote_control/state.py src/claude_remote_control/hooks/session_start.py
git commit -m "feat: expire previous sessions when new session starts in same tmux"
```

---

## Task 4: Send Notification for Expired/Processed Requests

**Files:**
- Modify: `src/claude_remote_control/daemon.py`

**Step 1: Add helper method to send expiry notification**

Add new method after `_handle_unknown_command`:

```python
    def _send_expiry_notification(self, reply: dict, entity_id: str, reason: str, details: str = ""):
        """Send notification email for expired or already processed request/session.

        Args:
            reply: The email reply dict containing 'from', 'subject' etc.
            entity_id: The request or session ID.
            reason: Short reason (e.g., "已过期", "已审批", "已拒绝")
            details: Additional details (e.g., timestamp)
        """
        logger.info(f"Sending expiry notification for {entity_id}: {reason}")

        try:
            machine_name = self.config.machine_name or "unknown"

            body = f"""[CRC] 请求已失效

请求 ID: #{entity_id}
状态: {reason}
{details}
此邮件无需再次回复。

如果您需要继续沟通，请回复最新的会话或权限请求邮件。
"""

            subject = f"⚠️ [CRC] [{machine_name}] 请求已失效 #{entity_id}"

            self.email_sender.send_email(
                to=self.config.receiver_email,
                subject=subject,
                body=body
            )

            logger.info(f"Expiry notification sent for {entity_id}")

        except Exception as e:
            logger.error(f"Failed to send expiry notification: {e}")
```

**Step 2: Modify _process_reply to check expiry status**

In `_process_reply`, after matching the entity_id but before processing commands, add expiry check:

```python
        # After line: logger.info(f"  ✓ Reply matched by {match_method}, request_id: {matched_request_id}")

        # Check if this is a session or request and if it's expired/processed
        if matched_request_id:
            # Try as request first
            request = self.state_manager.load_request(matched_request_id)
            if request:
                if request.status != "pending":
                    reason = {
                        "approved": "已审批",
                        "denied": "已拒绝",
                        "expired": "已过期"
                    }.get(request.status, request.status)
                    details = ""
                    if request.resolved_at:
                        details = f"处理时间: {request.resolved_at.astimezone().strftime('%Y-%m-%d %H:%M:%S')}"
                    self._send_expiry_notification(reply, matched_request_id, reason, details)
                    if message_id:
                        self._processed_message_ids.add(message_id)
                        self._save_processed_ids()
                    return
                elif request.is_expired():
                    self._send_expiry_notification(reply, matched_request_id, "已过期",
                        f"过期时间: {request.expires_at.astimezone().strftime('%Y-%m-%d %H:%M:%S')}")
                    if message_id:
                        self._processed_message_ids.add(message_id)
                        self._save_processed_ids()
                    return
            else:
                # Try as session
                session = self.state_manager.load_session(matched_request_id)
                if session:
                    if session.status == "expired":
                        self._send_expiry_notification(reply, matched_request_id, "会话已过期",
                            "同一 tmux 中已启动新的会话，旧会话已失效。")
                        if message_id:
                            self._processed_message_ids.add(message_id)
                            self._save_processed_ids()
                        return
                    elif session.status == "stopped":
                        self._send_expiry_notification(reply, matched_request_id, "会话已停止")
                        if message_id:
                            self._processed_message_ids.add(message_id)
                            self._save_processed_ids()
                        return
```

**Step 3: Commit**

```bash
git add src/claude_remote_control/daemon.py
git commit -m "feat: send notification for expired or already processed requests/sessions"
```

---

## Task 5: Auto-dismiss Expired Permission Prompt in Mail Me

**Files:**
- Modify: `src/claude_remote_control/daemon.py` (_handle_mail_me method)

**Step 1: Enhance _handle_mail_me to check if current permission is expired**

Locate the `_handle_mail_me` method. Modify the permission prompt handling:

```python
    def _handle_mail_me(self, entity_id: Optional[str] = None):
        """Handle 'mail me' command - trigger email dialogue channel."""
        logger.info(f"=== _handle_mail_me called with entity_id: {entity_id} ===")

        if not entity_id:
            logger.warning("No entity_id provided for mail me command")
            return

        # Get tmux session
        tmux_session_id = self._get_tmux_session_for_request(entity_id)
        if not tmux_session_id:
            logger.warning(f"No tmux session found for entity: {entity_id}")
            return

        logger.info(f"Found tmux session: {tmux_session_id} for entity: {entity_id}")

        try:
            screen_content = self.tmux.capture_pane(tmux_session_id, lines=200)
            logger.info(f"Captured {len(screen_content)} characters of screen content")

            # Check if currently on permission prompt
            if self._is_permission_prompt(screen_content):
                logger.info("Permission prompt detected")

                # Check if the associated permission request is expired or already processed
                should_press_no = True
                if entity_id:
                    request = self.state_manager.load_request(entity_id)
                    if request:
                        if request.status != "pending" or request.is_expired():
                            reason = "已过期" if request.is_expired() else f"已{request.status}"
                            logger.info(f"Permission {entity_id} is {reason}, will auto-dismiss")
                        # Always press No for mail me - we want to dismiss the prompt
                        # regardless of expiry status

                if should_press_no:
                    option_num = self._find_option_number(screen_content, "No")
                    if option_num:
                        logger.info(f"Found 'No' at option {option_num}, sending to {tmux_session_id}")
                        self.tmux.send_keys(tmux_session_id, option_num, enter=False)
                        time.sleep(MAIL_ME_RECOVERY_SECONDS)
                    else:
                        logger.warning("Cannot find 'No' option, proceeding to wake-up message")
            else:
                logger.info("No permission prompt detected, proceeding directly to wake-up message")

            # Inject wake-up message
            wakeup_message = "[Remote System : Init] IMPORTANT: The user is NOT at the terminal. User requested mail communication. Please set user presence to 'away' and YOU MUST USE ask_user_and_wait for further movement."
            logger.info(f"Injecting wake-up message to {tmux_session_id}")
            self.tmux.send_keys(tmux_session_id, wakeup_message, enter=True)

            logger.info(f"Mail me completed for entity {entity_id}")

        except Exception as e:
            logger.error(f"Error handling mail me command: {e}")
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/daemon.py
git commit -m "feat: auto-dismiss expired permission prompts during mail me"
```

---

## Task 6: Integration Test

**Files:**
- Test manually or create test script

**Step 1: Test permission expiry time display**

1. Trigger a permission request
2. Verify email shows "过期时间: YYYY-MM-DD HH:MM:SS"
3. Verify time is 6 hours in the future

**Step 2: Test session expiry**

1. Start session A in tmux
2. Start session B in same tmux
3. Reply to session A email
4. Verify notification email says "会话已过期"

**Step 3: Test permission already processed**

1. Trigger permission request
2. Reply "yes"
3. Reply to same email again
4. Verify notification email says "已审批"

**Step 4: Test permission expired**

1. Manually set a permission's expires_at to past
2. Reply to that email
3. Verify notification email says "已过期"

**Step 5: Commit final verification**

```bash
git add -A
git commit -m "test: verify expiry mechanism improvements"
```

---

## Summary

| Task | Description | Key Files |
|------|-------------|-----------|
| 1 | Extend expiry to 6 hours | constants.py, permission_request.py |
| 2 | Display expiry in emails | permission_request.py, batch_sender.py |
| 3 | Session expiry by tmux | state.py, session_start.py |
| 4 | Expiry notifications | daemon.py |
| 5 | Auto-dismiss expired prompt | daemon.py |
| 6 | Integration test | manual testing |
