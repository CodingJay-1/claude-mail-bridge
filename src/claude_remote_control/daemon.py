import time
import signal
import logging
import os
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, Set

from .config import Config, load_config, get_config_path
from .state import StateManager, Session, PermissionRequest
from .email_service import EmailSender, EmailReceiver
from .email_parser import parse_reply_content, extract_command, extract_batch_commands, classify_reply
from .tmux_controller import TmuxController
from .security import is_command_safe
from .constants import (
    BATCH_ACTION_DELAY_SECONDS,
    STALE_SENDING_FLAG_SECONDS,
    REQUEST_RETENTION_HOURS,
    PROCESSED_EMAILS_RETENTION_DAYS,
    SESSION_RETENTION_DAYS,
    CLEANUP_INTERVAL_HOURS
)

logger = logging.getLogger(__name__)

# Constants for timing
MAIL_ME_RECOVERY_SECONDS = 1.5    # Wait for REPL to recover after pressing No
CONFIG_RELOAD_INTERVAL_SECONDS = 60  # Reload config every 60 seconds (1 minute)


class Daemon:
    def __init__(self, config: Config, state_path: Path):
        self.config = config
        self.state_path = state_path
        self.state_manager = StateManager(state_path)
        self.email_sender = EmailSender(config.email)
        self.email_receiver = EmailReceiver(config.email)
        self.tmux = TmuxController()
        self.running = False
        self.pid = os.getpid()
        self._processed_message_ids: Set[str] = self._load_processed_ids()
        self._processed_ids_file = state_path / "processed_emails.json"
        self._last_cleanup_time: Optional[float] = None  # Track last full cleanup time
        self._last_config_reload_time: float = 0.0  # Track last config reload time

    def _load_processed_ids(self) -> Set[str]:
        """Load set of already processed message IDs."""
        path = self.state_path / "processed_emails.json"
        if path.exists():
            try:
                with open(path) as f:
                    return set(json.load(f))
            except Exception:
                pass
        return set()

    def _save_processed_ids(self):
        """Save processed message IDs to disk."""
        try:
            with open(self._processed_ids_file, 'w') as f:
                json.dump(list(self._processed_message_ids), f)
        except Exception as e:
            logger.warning(f"Failed to save processed IDs: {e}")

    def _reload_config(self):
        """Reload config file to update teammates_mail_list."""
        config_path = get_config_path()
        if config_path.exists():
            try:
                old_mail_list = self.config.teammates_mail_list.copy()
                self.config = load_config(config_path)
                new_mail_list = self.config.teammates_mail_list

                # Log changes in teammates_mail_list
                if old_mail_list != new_mail_list:
                    logger.info(f"Config reloaded, teammates_mail_list updated:")
                    logger.info(f"  Old: {old_mail_list}")
                    logger.info(f"  New: {new_mail_list}")
                else:
                    logger.debug("Config reloaded, teammates_mail_list unchanged")
            except Exception as e:
                logger.error(f"Failed to reload config: {e}", exc_info=True)
        else:
            logger.warning(f"Config file not found at {config_path}")

    def start(self):
        """Start the daemon main loop."""
        self.running = True
        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)

        # Run full cleanup on startup
        logger.info("Running startup cleanup...")
        self._run_full_cleanup()

        logger.info("Daemon started")

        try:
            while self.running:
                try:
                    self._poll_and_process()
                except KeyboardInterrupt:
                    logger.info("KeyboardInterrupt received, stopping...")
                    self.running = False
                    break
                except Exception as e:
                    logger.error(f"Error in main loop: {e}", exc_info=True)
                    # For critical errors, stop running
                    error_str = str(e).lower()
                    if "authentication" in error_str or "login" in error_str or "auth" in error_str:
                        logger.error("Authentication/login error, stopping daemon")
                        self.running = False
                        break

                # Check for config reload (every CONFIG_RELOAD_INTERVAL_SECONDS = 60 seconds)
                current_time = time.time()
                if current_time - self._last_config_reload_time >= CONFIG_RELOAD_INTERVAL_SECONDS:
                    self._reload_config()
                    self._last_config_reload_time = current_time

                # Only sleep if still running
                # Use segmented sleep for faster response to Ctrl+C
                if self.running:
                    for _ in range(10):  # Split into 10 small sleeps
                        if not self.running:
                            break
                        time.sleep(self.config.poll_interval / 10)
        except KeyboardInterrupt:
            logger.info("KeyboardInterrupt received, stopping...")
        finally:
            logger.info("Daemon stopped")

    def stop(self):
        """Stop the daemon."""
        self.running = False
        logger.info("Daemon stopping")

    def _handle_signal(self, signum, frame):
        """Handle stop signals gracefully."""
        logger.info(f"Received signal {signum}")
        self.stop()

    def _poll_and_process(self):
        """Poll for email replies and process them."""
        logger.debug("Polling for email replies...")

        replies = self.email_receiver.fetch_unread_replies()

        for reply in replies:
            # Process as normal reply
            self._process_reply(reply)

        # Cleanup expired requests (always)
        self._cleanup_expired_requests()

        # Run full cleanup periodically (every CLEANUP_INTERVAL_HOURS)
        self._check_periodic_cleanup()

    def _process_reply(self, reply: dict):
        """Process a single email reply."""
        message_id = reply.get('message_id', '')
        message_num = reply.get('message_num')  # Get PEEK message number
        from_addr = reply.get('from', '')
        in_reply_to = reply.get('in_reply_to', '')
        subject = reply.get('subject', '')

        # DEBUG: Log all reply details
        logger.info(f"=== PROCESSING REPLY ===")
        logger.info(f"  from: {from_addr}")
        logger.info(f"  expected: {self.config.receiver_email}")
        logger.info(f"  in_reply_to: {in_reply_to}")
        logger.info(f"  subject: {subject}")
        logger.info(f"  message_id: {message_id}")

        # Verify sender - must be from receiver_email
        if from_addr != self.config.receiver_email:
            logger.warning(f"  SKIP: Wrong sender")
            return

        # Must be a reply (have In-Reply-To header) OR subject contains our ID
        # Check In-Reply-To first, then fall back to subject matching
        is_ours = False
        match_method = None
        matched_request_id = None

        if in_reply_to:
            logger.info(f"  Checking In-Reply-To match...")
            matched_id = self._is_our_email_by_id(in_reply_to)
            if matched_id:
                is_ours = True
                match_method = "in_reply_to"
                matched_request_id = matched_id
                logger.info(f"  MATCH by In-Reply-To!")

        if not is_ours and subject:
            logger.info(f"  Checking subject match...")
            matched_id = self._is_our_email_by_subject(subject)
            if matched_id:
                is_ours = True
                match_method = "subject"
                matched_request_id = matched_id
                logger.info(f"  MATCH by subject!")

        if not is_ours:
            logger.warning(f"  SKIP: No match found (In-Reply-To or subject)")
            return

        logger.info(f"  ✓ Reply matched by {match_method}, request_id: {matched_request_id}")

        # Mark email as seen once we confirm it's our email
        # This prevents repeated processing/notifications
        if message_num:
            self.email_receiver.mark_as_seen(message_num)

        # Check if this is a session or request and if it's expired/processed
        # This check happens BEFORE message_id deduplication so we can notify users
        # about already-processed requests even if they reply to the same email
        if matched_request_id:
            # Try as request first
            request = self.state_manager.load_request(matched_request_id)
            if request:
                if request.status != "pending":
                    reason = {
                        "approved": "approved",
                        "denied": "denied",
                        "expired": "expired"
                    }.get(request.status, request.status)
                    details = ""
                    if request.resolved_at:
                        details = f"Processed at: {request.resolved_at.astimezone().strftime('%Y-%m-%d %H:%M:%S')}"
                    self._send_expiry_notification(reply, matched_request_id, reason, details)
                    if message_id:
                        self._processed_message_ids.add(message_id)
                        self._save_processed_ids()
                    return
                elif request.is_expired():
                    self._send_expiry_notification(reply, matched_request_id, "expired",
                        f"Expired at: {request.expires_at.astimezone().strftime('%Y-%m-%d %H:%M:%S')}")
                    if message_id:
                        self._processed_message_ids.add(message_id)
                        self._save_processed_ids()
                    return
            else:
                # Try as session
                session = self.state_manager.load_session(matched_request_id)
                if session:
                    # Real-time check: is this session superseded by a newer one?
                    # (More reliable than checking session.status which may not be updated)
                    latest_session = self.state_manager.find_latest_session_for_tmux(session.tmux_session_id)
                    if latest_session and latest_session.id != session.id:
                        logger.info(f"Session {session.id} superseded by {latest_session.id}")
                        self._send_expiry_notification(reply, matched_request_id, "Session expired",
                            f"A newer session exists for this tmux ({latest_session.id}). Please reply to the latest session email.")
                        if message_id:
                            self._processed_message_ids.add(message_id)
                            self._save_processed_ids()
                        return

                    if session.status == "expired":
                        self._send_expiry_notification(reply, matched_request_id, "Session expired",
                            "A new session has been started in the same tmux. The old session is invalid.")
                        if message_id:
                            self._processed_message_ids.add(message_id)
                            self._save_processed_ids()
                        return
                    elif session.status == "stopped":
                        self._send_expiry_notification(reply, matched_request_id, "Session stopped")
                        if message_id:
                            self._processed_message_ids.add(message_id)
                            self._save_processed_ids()
                        return

        # Skip if this email was already processed (after expiry check)
        # Notify user that this email was already processed
        if message_id and message_id in self._processed_message_ids:
            logger.info(f"  Email already processed, sending notification")
            self._send_expiry_notification(reply, matched_request_id or "unknown", "Email already processed", "Cannot accept further requests. To continue communication, please reply to the latest email.")
            return

        # Mark as processed BEFORE handling to prevent re-processing on error
        if message_id:
            self._processed_message_ids.add(message_id)
            self._save_processed_ids()

        # Parse content
        raw_body = reply.get('body', '')
        cleaned = parse_reply_content(raw_body)
        logger.info(f"  Cleaned body: {cleaned[:100] if cleaned else 'EMPTY'}...")

        if not cleaned:
            return

        # Extract commands (supports batch format like "yes yes no")
        commands = extract_batch_commands(cleaned)
        logger.info(f"  Extracted commands: {commands}")

        if not commands:
            self._handle_unknown_command(reply, matched_request_id)
            return

        # Check if this is a batch request
        is_batch, request_ids = self._get_batch_info(matched_request_id)
        logger.info(f"  is_batch: {is_batch}, request_ids: {request_ids}")

        # Handle mail_me specially (only applies to first command)
        if commands[0] == 'mail_me':
            self._handle_mail_me(matched_request_id, reply, cleaned)
            return

        if is_batch and len(request_ids) > 1:
            # Batch processing with individual actions
            logger.info(f"Processing batch with commands: {commands}")
            self._process_batch_with_actions(request_ids, commands, reply)
        else:
            # Single request - use first command
            action = commands[0]
            request = self.state_manager.load_request(request_ids[0])
            if request:
                success, reason = self._execute_single_action(request, action)
                if not success:
                    logger.warning(f"Failed to execute action '{action}' for request {request_ids[0]}: {reason}")
                    # Send notification to user about the failure
                    self._send_expiry_notification(reply, request_ids[0], "操作执行失败", reason)

    def _get_batch_requests(self, email_thread_id: str) -> list:
        """Get all requests that share the same email_thread_id (batch).

        Returns a list of request IDs in the batch, sorted by created_at.
        """
        batch_requests = []
        for path in (self.state_path / "requests").glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                if data.get("email_thread_id") == email_thread_id:
                    batch_requests.append({
                        "id": path.stem,
                        "created_at": data.get("created_at", "")
                    })
            except Exception as e:
                logger.warning(f"Error reading {path}: {e}")
                continue

        # Sort by created_at
        batch_requests.sort(key=lambda x: x.get("created_at", ""))
        return [r["id"] for r in batch_requests]

    def _get_batch_info(self, request_id: str) -> tuple[bool, list[str]]:
        """Check if request is part of a batch and get all batch request IDs.

        Returns:
            Tuple of (is_batch, request_ids)
            - is_batch: True if request has batch_id
            - request_ids: List of all request IDs in the batch (sorted by created_at)
        """
        request_path = self.state_path / "requests" / f"{request_id}.json"
        if not request_path.exists():
            return False, [request_id]

        try:
            with open(request_path) as f:
                data = json.load(f)

            if "batch_id" not in data:
                return False, [request_id]

            email_thread_id = data.get("email_thread_id")
            if not email_thread_id:
                return False, [request_id]

            batch_ids = self._get_batch_requests(email_thread_id)
            return True, batch_ids

        except Exception as e:
            logger.warning(f"Error reading request {request_id}: {e}")
            return False, [request_id]

    def _execute_single_action(self, request: PermissionRequest, action: str) -> tuple[bool, str]:
        """Execute a single action on a single request.

        Unified handler for yes/no/always actions.

        Args:
            request: The permission request to act on
            action: One of 'yes', 'no', 'always'

        Returns:
            Tuple of (success, reason) where reason explains why it failed
        """
        if not request.is_pending():
            logger.warning(f"Request {request.id} is not pending (status: {request.status})")
            return False, f"Request status is {request.status}, cannot execute"

        # Get tmux session
        tmux_session_id = request.tmux_session_id or request.tmux_session
        if not tmux_session_id:
            logger.error(f"No tmux session for request {request.id}")
            return False, "Cannot find corresponding tmux session"

        try:
            # Capture screen
            screen_content = self.tmux.capture_pane(tmux_session_id, lines=200)

            # Find option number (action is 'yes', 'no', or 'always')
            option_num = self._find_option_number(screen_content, action)
            if not option_num:
                logger.warning(f"Cannot find '{action}' option for request {request.id}")
                return False, f"Cannot find '{action}' option in terminal (may already be processed or session ended)"

            # Send keystroke
            logger.info(f"Sending option {option_num} ({action}) for request {request.id}")
            self.tmux.send_keys(tmux_session_id, option_num, enter=False)

            # Update request status
            if action in ('yes', 'always'):
                request.status = 'approved'
            else:
                request.status = 'denied'
            self.state_manager.save_request(request)

            logger.info(f"Executed {action} for request {request.id}")
            return True, ""

        except Exception as e:
            logger.error(f"Error executing {action} for request {request.id}: {e}")
            return False, f"Execution error: {e}"

    def _process_batch_with_actions(self, request_ids: list[str], actions: list[str], reply: dict = None) -> None:
        """Process batch requests with individual actions.

        Args:
            request_ids: List of request IDs in the batch
            actions: List of actions ('yes', 'no', 'always') for each request
            reply: The email reply dict for sending notifications
        """
        logger.info(f"Processing batch: {len(request_ids)} requests, {len(actions)} actions")

        # Pair requests with actions (zip truncates to shorter list)
        for i, (request_id, action) in enumerate(zip(request_ids, actions)):
            logger.info(f"Batch item {i+1}: request={request_id}, action={action}")

            request = self.state_manager.load_request(request_id)
            if not request:
                logger.warning(f"Request {request_id} not found, skipping")
                continue

            success, reason = self._execute_single_action(request, action)
            if success:
                # Wait for terminal to process before next request
                time.sleep(BATCH_ACTION_DELAY_SECONDS)
            elif reply:
                # Send notification about the failure
                logger.warning(f"Failed to execute '{action}' for {request_id}: {reason}")
                self._send_expiry_notification(reply, request_id, "Action execution failed", reason)

        logger.info(f"Batch processing complete: {min(len(request_ids), len(actions))} items processed")

    def _is_our_email_by_id(self, message_id: str) -> Optional[str]:
        """Check if a message ID belongs to one of our sent emails.

        Returns the matched request/session ID if found, None otherwise.
        """
        logger.info(f"    _is_our_email_by_id checking: {message_id[:50]}...")
        # Check against all known email_thread_ids in sessions and requests
        for path in (self.state_path / "sessions").glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                stored_id = data.get("email_thread_id", "")
                if stored_id and stored_id == message_id:
                    logger.info(f"    Found match in session: {path.name}")
                    return path.stem  # Return session ID (filename without .json)
            except Exception as e:
                logger.warning(f"    Error reading {path}: {e}")
                continue

        for path in (self.state_path / "requests").glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                stored_id = data.get("email_thread_id", "")
                if stored_id and stored_id == message_id:
                    logger.info(f"    Found match in request: {path.name}")
                    return path.stem  # Return request ID
            except Exception as e:
                logger.warning(f"    Error reading {path}: {e}")
                continue

        logger.info(f"    No match found by ID")
        return None

    def _is_our_email_by_subject(self, subject: str) -> Optional[str]:
        """Check if subject contains one of our request/session/batch IDs.

        Returns the matched request/session/batch ID if found, None otherwise.
        """
        import re
        logger.info(f"    _is_our_email_by_subject checking: {subject}")

        # Match #perm_xxx, #session_xxx, or #batch_xxx in subject
        match = re.search(r'#(perm_[a-z0-9]+|session_[a-z0-9]+|batch_[a-z0-9_]+)', subject, re.IGNORECASE)
        if not match:
            logger.info(f"    No ID pattern found in subject")
            return None

        entity_id = match.group(1)
        logger.info(f"    Found ID in subject: {entity_id}")

        # Handle batch_id - find the first request in the batch
        if entity_id.startswith("batch_"):
            logger.info(f"    Detected batch_id, searching for requests with this batch_id")
            for path in (self.state_path / "requests").glob("*.json"):
                try:
                    with open(path) as f:
                        data = json.load(f)
                    if data.get("batch_id") == entity_id:
                        logger.info(f"    ✓ MATCH: Found batch request: {path.stem}")
                        return path.stem  # Return first matching request ID
                except Exception as e:
                    logger.warning(f"    Error reading {path}: {e}")
                    continue
            logger.info(f"    ✗ No requests found for batch_id: {entity_id}")
            return None

        # Check if this ID exists in our requests or sessions
        request_path = self.state_path / "requests" / f"{entity_id}.json"
        logger.info(f"    Request path: {request_path}")
        logger.info(f"    Request path exists: {request_path.exists()}")
        if request_path.exists():
            logger.info(f"    ✓ MATCH: Found in requests!")
            return entity_id

        session_path = self.state_path / "sessions" / f"{entity_id}.json"
        logger.info(f"    Session path: {session_path}")
        logger.info(f"    Session path exists: {session_path.exists()}")
        if session_path.exists():
            logger.info(f"    ✓ MATCH: Found in sessions!")
            return entity_id

        logger.info(f"    ✗ No match: ID {entity_id} not found")
        return None

    def _handle_mail_me(self, entity_id: Optional[str] = None, reply: dict = None, user_message: str = ""):
        """Handle 'mail me' command - trigger email dialogue channel.

        This implements the mail me mechanism:
        - Works from both session emails and permission emails
        - Detects if currently on permission prompt
        - If on prompt: press No first, then inject wake-up message
        - If not on prompt: directly inject wake-up message

        Args:
            entity_id: The session ID (session_xxx) or request ID (perm_xxx)
            reply: The email reply dict containing 'from', 'subject' etc.
            user_message: The parsed user message from the email
        """
        logger.info(f"=== _handle_mail_me called with entity_id: {entity_id} ===")

        if not entity_id:
            logger.warning("No entity_id provided for mail me command")
            return

        # Get tmux session - works for both session_xxx and perm_xxx
        tmux_session_id = self._get_tmux_session_for_request(entity_id)
        if not tmux_session_id:
            logger.warning(f"No tmux session found for entity: {entity_id}")
            return

        logger.info(f"Found tmux session: {tmux_session_id} for entity: {entity_id}")

        try:
            # Capture screen content
            screen_content = self.tmux.capture_pane(tmux_session_id, lines=200)
            logger.info(f"Captured {len(screen_content)} characters of screen content")

            # Check if currently on permission prompt
            if self._is_permission_prompt(screen_content):
                logger.info("Permission prompt detected")

                # Check if the associated permission request is expired or already processed
                # Note: We always press No for mail me regardless of expiry status,
                # because the user wants to communicate with AI, not approve/deny the permission.
                if entity_id:
                    request = self.state_manager.load_request(entity_id)
                    if request:
                        if request.status != "pending" or request.is_expired():
                            reason = "expired" if request.is_expired() else request.status
                            logger.info(f"Permission {entity_id} is {reason}, will auto-dismiss")

                # Dismiss the prompt - try No first, then Esc as fallback
                option_num = self._find_option_number(screen_content, "No")
                if option_num:
                    logger.info(f"Found 'No' at option {option_num}, sending to {tmux_session_id}")
                    self.tmux.send_keys(tmux_session_id, option_num, enter=False)
                else:
                    logger.info("No option not found, sending Escape key")
                    self.tmux.send_keys(tmux_session_id, "Escape", enter=False)

                # Wait for REPL to recover
                time.sleep(MAIL_ME_RECOVERY_SECONDS)
            else:
                logger.info("No permission prompt detected, proceeding directly to wake-up message")

            # Inject wake-up message with user's email content
            user_content = f"\n\n--- User's Email ---\n{user_message}" if user_message else ""
            wakeup_message = f"[Remote System : Wakeup] User requested mail communication.{user_content}\n\nIMPORTANT: The user is NOT at the terminal. YOU MUST USE mail_user_and_wait for further movement."
            logger.info(f"Injecting wake-up message to {tmux_session_id}")
            self.tmux.send_keys(tmux_session_id, wakeup_message, enter=True)

            logger.info(f"Mail me completed for entity {entity_id}")

        except Exception as e:
            logger.error(f"Error handling mail me command: {e}")

    def _handle_unknown_command(self, reply: dict, request_id: str):
        """Handle unrecognized command by sending guidance email.

        Sends guidance email to inform user about available commands.

        Args:
            reply: The email reply dict containing 'from', 'subject' etc.
            request_id: The session ID or request ID.
        """
        logger.info(f"=== _handle_unknown_command called for request_id: {request_id} ===")

        # Get tmux session info for context
        tmux_session_id = self._get_tmux_session_for_request(request_id)

        # Get the original user message from the reply
        raw_body = reply.get('body', '')
        cleaned = parse_reply_content(raw_body)

        # Send guidance email
        try:
            machine_name = self.config.machine_name or "unknown"

            body = f"""[CRC] Unrecognized command

Your reply: {cleaned[:100]}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Available commands:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Reply yes - Approve current request
Reply no - Deny current request
Reply mail me - Deny and communicate with Claude via email

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

            subject = f"❓ [CRC] [{machine_name}] Command guidance"

            self.email_sender.send_email(
                to=self.config.receiver_email,
                subject=subject,
                body=body
            )

            logger.info(f"Guidance email sent for unrecognized command")

        except Exception as e:
            logger.error(f"Failed to send guidance email: {e}")

    def _send_expiry_notification(self, reply: dict, entity_id: str, reason: str, details: str = ""):
        """Send notification email for expired or already processed request/session.

        Args:
            reply: The email reply dict containing 'from', 'subject' etc.
            entity_id: The request or session ID.
            reason: Short reason (e.g., "expired", "approved", "denied")
            details: Additional details (e.g., timestamp)
        """
        logger.info(f"Sending expiry notification for {entity_id}: {reason}")

        try:
            machine_name = self.config.machine_name or "unknown"

            body = f"""[CRC] Request invalid

Request ID: #{entity_id}
Status: {reason}
{details}
No need to reply to this email.

If you need to continue communication, please reply to the latest session or permission request email.
"""

            subject = f"⚠️ [CRC] [{machine_name}] Request invalid #{entity_id}"

            self.email_sender.send_email(
                to=self.config.receiver_email,
                subject=subject,
                body=body
            )

            logger.info(f"Expiry notification sent for {entity_id}")

        except Exception as e:
            logger.error(f"Failed to send expiry notification: {e}")

    def _get_tmux_session_for_request(self, request_id: Optional[str]) -> Optional[str]:
        """Get tmux session ID for a request or session.

        Args:
            request_id: The request or session ID.

        Returns:
            The tmux session ID, or None if not found.
        """
        if not request_id:
            return None

        # Try loading as a request first
        request = self.state_manager.load_request(request_id)
        if request:
            tmux_session_id = request.tmux_session_id
            if not tmux_session_id:
                tmux_session_id = request.tmux_session
            return tmux_session_id

        # Try loading as a session
        session = self.state_manager.load_session(request_id)
        if session:
            return session.tmux_session_id or session.tmux_session

        return None

    def _find_option_number(self, screen_content: str, keyword: str) -> Optional[str]:
        """Find the option number by keyword matching.

        Args:
            screen_content: The captured screen content
            keyword: The action to search for (e.g., "yes", "no", "always")

        Returns:
            The option number as a string (e.g., '1', '2'), or None if not found

        Matching rules:
        - yes → matches option line containing "yes"
        - no → matches option line containing "no"
        - always → matches option line containing both "yes" AND ("don't ask" or "allow")
        """
        # Extract all option lines (e.g., "1. Yes", "2) No", "(3) Yes, and don't ask again")
        option_lines = re.findall(r'^\s*(\d+)[\.\)]\s*(.+)$', screen_content, re.MULTILINE)

        for num, text in option_lines:
            text_lower = text.lower()

            if keyword == 'yes':
                if 'yes' in text_lower:
                    return num

            elif keyword == 'no':
                if 'no' in text_lower:
                    return num

            elif keyword == 'always':
                # always requires both "yes" AND ("don't ask" or "allow")
                has_yes = 'yes' in text_lower
                has_always_indicator = (
                    "don't ask" in text_lower or
                    "dont ask" in text_lower or
                    'allow' in text_lower
                )
                if has_yes and has_always_indicator:
                    return num

        return None

    def _is_permission_prompt(self, screen_content: str) -> bool:
        """Detect if the screen content shows a permission prompt.

        Args:
            screen_content: The captured screen content

        Returns:
            True if a permission prompt is detected, False otherwise
        """
        if not screen_content:
            return False

        # Patterns that indicate a permission prompt
        patterns = [
            r'Claude\s+requests?\s+permission',
            r'Allow\s+Claude\s+to',
            r'\d+\.\s*(Yes|No|Always)',  # Option list format like "1. Yes"
        ]

        for pattern in patterns:
            if re.search(pattern, screen_content, re.IGNORECASE):
                return True

        return False

    def _cleanup_expired_requests(self):
        """Remove expired requests and old pending directories."""

        # Clean up expired requests (older than REQUEST_RETENTION_HOURS)
        requests_dir = self.state_path / "requests"
        if requests_dir.exists():
            cutoff_time = datetime.now(timezone.utc) - timedelta(hours=REQUEST_RETENTION_HOURS)

            for path in requests_dir.glob("*.json"):
                try:
                    with open(path) as f:
                        data = json.load(f)

                    # Check created_at
                    created_at_str = data.get("created_at", "")
                    if created_at_str:
                        try:
                            if created_at_str.endswith('Z'):
                                created_at_str = created_at_str[:-1] + '+00:00'
                            created_at = datetime.fromisoformat(created_at_str)

                            # Only remove expired and already resolved requests
                            if created_at < cutoff_time and data.get("status") in ("approved", "denied", "expired"):
                                path.unlink()
                                logger.debug(f"Cleaned up expired request: {path.name}")
                        except (ValueError, KeyError) as e:
                            logger.warning(f"Failed to parse created_at for {path}: {e}")
                except Exception as e:
                    logger.warning(f"Failed to process {path}: {e}")

        # Clean up old pending directories (empty or older than 1 hour)
        pending_dir = self.state_path / "pending"
        if pending_dir.exists():
            for session_dir in pending_dir.iterdir():
                if not session_dir.is_dir():
                    continue

                try:
                    # Remove empty directories
                    if not any(session_dir.iterdir()):
                        session_dir.rmdir()
                        logger.debug(f"Removed empty pending directory: {session_dir.name}")
                        continue

                    # Remove old directories (check .sending flag)
                    sending_flag = session_dir / ".sending"
                    if sending_flag.exists():
                        flag_age = time.time() - sending_flag.stat().st_mtime
                        if flag_age > STALE_SENDING_FLAG_SECONDS:
                            # Remove stale sending flag and directory
                            logger.warning(f"Removing stale pending directory (old .sending flag): {session_dir.name}")
                            for f in session_dir.iterdir():
                                f.unlink(missing_ok=True)
                            session_dir.rmdir()
                except Exception as e:
                    logger.warning(f"Failed to clean pending directory {session_dir}: {e}")

    def _check_periodic_cleanup(self):
        """Check if periodic cleanup should run and execute if needed."""
        current_time = time.time()

        # Initialize last cleanup time if not set
        if self._last_cleanup_time is None:
            self._last_cleanup_time = current_time
            return

        # Check if enough time has passed
        hours_since_cleanup = (current_time - self._last_cleanup_time) / 3600
        if hours_since_cleanup >= CLEANUP_INTERVAL_HOURS:
            logger.info(f"Running periodic cleanup (last cleanup: {hours_since_cleanup:.1f} hours ago)")
            self._run_full_cleanup()
            self._last_cleanup_time = current_time

    def _run_full_cleanup(self):
        """Run all cleanup tasks."""
        self._cleanup_expired_requests()
        self._cleanup_old_processed_emails()
        self._cleanup_old_sessions()

    def _cleanup_old_processed_emails(self):
        """Clean up old entries from processed_emails.json."""

        if not self._processed_ids_file.exists():
            return

        # For processed_emails.json, we don't have timestamps,
        # so we just limit the size to prevent unbounded growth.
        # Keep only the most recent 10000 entries (should be plenty)
        MAX_ENTRIES = 10000

        if len(self._processed_message_ids) > MAX_ENTRIES:
            # Convert to list, keep last MAX_ENTRIES
            ids_list = list(self._processed_message_ids)
            self._processed_message_ids = set(ids_list[-MAX_ENTRIES:])
            self._save_processed_ids()
            logger.info(f"Trimmed processed_emails.json to {MAX_ENTRIES} entries")

    def _cleanup_old_sessions(self):
        """Clean up old stopped sessions."""

        sessions_dir = self.state_path / "sessions"
        if not sessions_dir.exists():
            return

        cutoff_time = datetime.now(timezone.utc) - timedelta(days=SESSION_RETENTION_DAYS)
        cleaned_count = 0

        for path in sessions_dir.glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)

                # Check stopped_at for stopped sessions
                stopped_at_str = data.get("stopped_at", "")
                status = data.get("status", "")

                if status == "stopped" and stopped_at_str:
                    try:
                        if stopped_at_str.endswith('Z'):
                            stopped_at_str = stopped_at_str[:-1] + '+00:00'
                        stopped_at = datetime.fromisoformat(stopped_at_str)

                        if stopped_at < cutoff_time:
                            path.unlink()
                            cleaned_count += 1
                            logger.debug(f"Cleaned up old session: {path.name}")
                    except (ValueError, KeyError) as e:
                        logger.warning(f"Failed to parse stopped_at for {path}: {e}")

            except Exception as e:
                logger.warning(f"Failed to process session {path}: {e}")

        if cleaned_count > 0:
            logger.info(f"Cleaned up {cleaned_count} old sessions (older than {SESSION_RETENTION_DAYS} days)")
