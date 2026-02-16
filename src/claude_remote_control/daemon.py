import time
import signal
import logging
import os
import json
import re
from pathlib import Path
from typing import Optional, Set

from .config import Config
from .state import StateManager, Session, PermissionRequest
from .email_service import EmailSender, EmailReceiver
from .email_parser import parse_reply_content, extract_command
from .tmux_controller import TmuxController
from .security import is_command_safe

logger = logging.getLogger(__name__)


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

    def start(self):
        """Start the daemon main loop."""
        self.running = True
        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)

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
                    # 对于严重错误，停止运行
                    error_str = str(e).lower()
                    if "authentication" in error_str or "login" in error_str or "auth" in error_str:
                        logger.error("Authentication/login error, stopping daemon")
                        self.running = False
                        break

                # 只在仍然运行时才 sleep
                # 使用分段 sleep 以便更快响应 Ctrl+C
                if self.running:
                    for _ in range(10):  # 分成 10 次小 sleep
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
            self._process_reply(reply)

        # Cleanup expired requests
        self._cleanup_expired_requests()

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

        # Skip if already processed
        if message_id and message_id in self._processed_message_ids:
            logger.info(f"  SKIP: Already processed")
            return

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

        # Extract command
        cmd_type, arg = extract_command(cleaned)
        logger.info(f"  Command: {cmd_type}, arg: {arg}")

        # Handle command - pass the matched request_id
        if cmd_type == 'yes':
            self._handle_yes(matched_request_id)
        elif cmd_type == 'no':
            self._handle_no(matched_request_id)
        elif cmd_type == 'always':
            self._handle_always(matched_request_id)
        elif cmd_type == 'mail_me':
            self._handle_mail_me(matched_request_id)
        elif cmd_type == 'unknown':
            self._handle_unknown_command(reply, matched_request_id)

        # After successful command handling, mark email as seen
        if message_num and cmd_type in ('yes', 'no', 'always', 'mail_me', 'unknown'):
            self.email_receiver.mark_as_seen(message_num)
            logger.info(f"Marked email {message_num} as seen after processing {cmd_type}")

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
        """Check if subject contains one of our request/session IDs.

        Returns the matched request/session ID if found, None otherwise.
        """
        import re
        logger.info(f"    _is_our_email_by_subject checking: {subject}")

        # Match #perm_xxx or #session_xxx in subject
        match = re.search(r'#(perm_[a-z0-9]+|session_[a-z0-9]+)', subject, re.IGNORECASE)
        if not match:
            logger.info(f"    No ID pattern found in subject")
            return None

        entity_id = match.group(1)
        logger.info(f"    Found ID in subject: {entity_id}")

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

    def _handle_yes(self, request_id: Optional[str] = None):
        """Handle yes command with smart mapping.

        Args:
            request_id: The specific request ID from the email reply.
                       If None, falls back to the latest pending request.
        """
        logger.info(f"=== _handle_yes called with request_id: {request_id} ===")

        # Get the specific request or fall back to latest pending
        if request_id:
            request = self.state_manager.load_request(request_id)
            if not request:
                logger.error(f"Request {request_id} not found")
                return
        else:
            pending = self.state_manager.list_pending_requests()
            request = pending[0] if pending else None

        if not request:
            logger.warning("No pending request found for yes command")
            return

        logger.info(f"Processing request: {request.id}, status: {request.status}")

        # Validate request
        if not request.is_pending():
            logger.warning(f"Request {request.id} is not pending (status: {request.status})")
            return

        # Get tmux session id directly from request (no need to look up session)
        tmux_session_id = request.tmux_session_id
        if not tmux_session_id:
            logger.info(f"No tmux_session_id in request, using tmux_session name: {request.tmux_session}")
            tmux_session_id = request.tmux_session

        logger.info(f"Using tmux_session_id: {tmux_session_id} (from request)")

        # Capture screen and find option number
        try:
            logger.info(f"Capturing screen from tmux session: {tmux_session_id}")
            # Capture more lines to ensure we get the permission dialog
            # which might have scrolled up due to Claude's output
            screen_content = self.tmux.capture_pane(tmux_session_id, lines=200)
            logger.info(f"Captured {len(screen_content)} characters of screen content")

            option_num = self._find_option_number(screen_content, "Yes")
            logger.info(f"Found 'Yes' option number: {option_num}")

            if not option_num:
                logger.warning(f"Cannot find 'Yes' option in screen")
                # Save screen content for debugging
                debug_file = Path.home() / ".claude-remote-control" / "debug_screen.txt"
                with open(debug_file, 'w') as f:
                    f.write(f"=== Screen content when 'Yes' not found ===\n")
                    f.write(f"Request ID: {request.id}\n")
                    f.write(f"Length: {len(screen_content)} chars\n")
                    f.write("=" * 50 + "\n")
                    f.write(screen_content)
                logger.info(f"Screen content saved to {debug_file}")
                return

            logger.info(f"Sending option {option_num} to tmux session {tmux_session_id}")

            # Send the number (without Enter)
            self.tmux.send_keys(tmux_session_id, option_num, enter=False)

            request.status = 'approved'
            self.state_manager.save_request(request)
            logger.info(f"Approved request {request.id}")

        except Exception as e:
            logger.error(f"Error handling yes command: {e}")

    def _handle_no(self, request_id: Optional[str] = None):
        """Handle no command with smart mapping."""
        logger.info(f"=== _handle_no called with request_id: {request_id} ===")

        # Get the specific request or fall back to latest pending
        if request_id:
            request = self.state_manager.load_request(request_id)
        else:
            pending = self.state_manager.list_pending_requests()
            request = pending[0] if pending else None

        if not request or not request.is_pending():
            logger.warning(f"No valid pending request for no command")
            return

        logger.info(f"Processing request: {request.id}")

        # Get tmux session id directly from request (no need to look up session)
        tmux_session_id = request.tmux_session_id
        if not tmux_session_id:
            logger.info(f"No tmux_session_id in request, using tmux_session name: {request.tmux_session}")
            tmux_session_id = request.tmux_session

        logger.info(f"Using tmux_session_id: {tmux_session_id} (from request)")

        # Capture screen and find option number
        try:
            # Capture more lines to ensure we get the permission dialog
            # which might have scrolled up due to Claude's output
            screen_content = self.tmux.capture_pane(tmux_session_id, lines=200)
            option_num = self._find_option_number(screen_content, "No")
            logger.info(f"Found 'No' option number: {option_num}")

            if not option_num:
                logger.warning(f"Cannot find 'No' option in screen")
                return

            logger.info(f"Sending option {option_num} to tmux session {tmux_session_id}")

            self.tmux.send_keys(tmux_session_id, option_num, enter=False)

            request.status = 'denied'
            self.state_manager.save_request(request)
            logger.info(f"Denied request {request.id}")

        except Exception as e:
            logger.error(f"Error handling no command: {e}")

    def _handle_always(self, request_id: Optional[str] = None):
        """Handle always command - approve and add to whitelist.

        Args:
            request_id: The specific request ID from the email reply.
                       If None, falls back to the latest pending request.
        """
        from .whitelist import add_to_whitelist

        logger.info(f"=== _handle_always called with request_id: {request_id} ===")

        # Get the specific request or fall back to latest pending
        if request_id:
            request = self.state_manager.load_request(request_id)
        else:
            pending = self.state_manager.list_pending_requests()
            request = pending[0] if pending else None

        if not request or not request.is_pending():
            logger.warning(f"No valid pending request for always command")
            return

        logger.info(f"Processing request: {request.id}")

        # Get tmux session id directly from request (no need to look up session)
        tmux_session_id = request.tmux_session_id
        if not tmux_session_id:
            logger.info(f"No tmux_session_id in request, using tmux_session name: {request.tmux_session}")
            tmux_session_id = request.tmux_session

        logger.info(f"Using tmux_session_id: {tmux_session_id} (from request)")

        # Capture screen and find "Always" option
        try:
            # Capture more lines to ensure we get the permission dialog
            # which might have scrolled up due to Claude's output
            screen_content = self.tmux.capture_pane(tmux_session_id, lines=200)
            option_num = self._find_option_number(screen_content, "Always")

            if not option_num:
                logger.warning(f"Cannot find 'Always' option in screen")
                return

            logger.info(f"Found 'Always' at option {option_num}, sending to {tmux_session_id}")

            # Send the number (without Enter)
            self.tmux.send_keys(tmux_session_id, option_num, enter=False)

            # Add to whitelist
            tool = request.request.get("tool", "")
            args = request.request
            add_to_whitelist(tool, args)

            request.status = 'approved'
            self.state_manager.save_request(request)
            logger.info(f"Approved request {request.id} and added to whitelist")

        except Exception as e:
            logger.error(f"Error handling always command: {e}")

    def _handle_mail_me(self, entity_id: Optional[str] = None):
        """Handle 'mail me' command - trigger email dialogue channel.

        This implements the mail me mechanism:
        - Works from both session emails and permission emails
        - Detects if currently on permission prompt
        - If on prompt: press No first, then inject wake-up message
        - If not on prompt: directly inject wake-up message

        Args:
            entity_id: The session ID (session_xxx) or request ID (perm_xxx)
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
                logger.info("Permission prompt detected, pressing No first")

                # Find and inject 'No' option
                option_num = self._find_option_number(screen_content, "No")
                if option_num:
                    logger.info(f"Found 'No' at option {option_num}, sending to {tmux_session_id}")
                    self.tmux.send_keys(tmux_session_id, option_num, enter=False)

                    # Wait for REPL to recover
                    time.sleep(1.5)
                else:
                    logger.warning("Cannot find 'No' option, proceeding to wake-up message")
            else:
                logger.info("No permission prompt detected, proceeding directly to wake-up message")

            # Inject wake-up message
            wakeup_message = "[Remote System] User requested mail communication. Please use ask_user_and_wait."
            logger.info(f"Injecting wake-up message to {tmux_session_id}")
            self.tmux.send_keys(tmux_session_id, wakeup_message, enter=True)

            logger.info(f"Mail me completed for entity {entity_id}")

        except Exception as e:
            logger.error(f"Error handling mail me command: {e}")

    def _handle_unknown_command(self, reply: dict, request_id: str):
        """Handle unrecognized command by sending guidance email.

        发送指导邮件，告知用户可用的命令列表。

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

            body = f"""[CRC] 无法识别的命令

您回复的内容: {cleaned[:100]}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
可用的命令:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

回复 yes - 批准当前请求
回复 no - 拒绝当前请求
回复 always - 总是批准（添加到白名单）
回复 mail me - 拒绝并通过邮件与 Claude 沟通

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

            subject = f"❓ [CRC] [{machine_name}] 命令指导"

            self.email_sender.send_email(
                to=self.config.receiver_email,
                subject=subject,
                body=body
            )

            logger.info(f"Guidance email sent for unrecognized command")

        except Exception as e:
            logger.error(f"Failed to send guidance email: {e}")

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
        """Find the number corresponding to a keyword in screen content.

        Args:
            screen_content: The captured screen content
            keyword: The keyword to search for (e.g., "Yes", "No", "Always")

        Returns:
            The option number as a string (e.g., '1', '2'), or None if not found

        Example:
            screen_content contains "1. Yes" → returns '1'
            screen_content contains "2. No" → returns '2'
            screen_content contains "1 Yes" → returns '1'
        """
        # Try multiple patterns to match different formats
        patterns = [
            rf'(\d+)\.\s*{keyword}',      # "1. Yes"
            rf'(\d+)\s+{keyword}',         # "1 Yes" or "1  Yes"
            rf'\((\d+)\)\s*{keyword}',     # "(1) Yes"
            rf'(\d+)\)\s*{keyword}',       # "1) Yes"
        ]

        for pattern in patterns:
            match = re.search(pattern, screen_content, re.IGNORECASE)
            if match:
                return match.group(1)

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
        """Remove expired request files."""
        # TODO: Implement based on retention policy
        pass
