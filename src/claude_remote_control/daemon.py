import time
import signal
import logging
import os
import json
from pathlib import Path
from typing import Optional, Set

from .config import Config
from .state import StateManager, Session, PermissionRequest
from .email_service import EmailSender, EmailReceiver
from .email_parser import parse_reply_content, extract_command
from .tmux_controller import TmuxController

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
        from_addr = reply.get('from', '')
        in_reply_to = reply.get('in_reply_to', '')

        # Debug: log full reply info
        logger.info(f"Processing reply - from: {from_addr}, expected: {self.config.receiver_email}")
        logger.debug(f"Full reply: message_id={message_id}, in_reply_to={in_reply_to}")

        # Skip if already processed
        if message_id and message_id in self._processed_message_ids:
            logger.debug(f"Skipping already processed email: {message_id}")
            return

        # Verify sender - must be from receiver_email
        if from_addr != self.config.receiver_email:
            logger.warning(f"Ignoring reply from non-receiver: {from_addr}")
            return

        # Must be a reply (have In-Reply-To header) to avoid processing our own sent emails
        if not in_reply_to:
            logger.debug(f"Ignoring email without In-Reply-To header (not a reply)")
            return

        # Verify In-Reply-To matches one of our sent emails
        if not self._is_our_email(in_reply_to):
            logger.warning(f"Ignoring reply to unknown email: {in_reply_to[:50]}...")
            return

        # Mark as processed BEFORE handling to prevent re-processing on error
        if message_id:
            self._processed_message_ids.add(message_id)
            self._save_processed_ids()

        # Parse content
        raw_body = reply.get('body', '')
        cleaned = parse_reply_content(raw_body)

        if not cleaned:
            return

        # Extract command
        cmd_type, arg = extract_command(cleaned)
        logger.info(f"Received command: {cmd_type} with arg: {arg}")

        # Handle command
        if cmd_type == 'approve':
            self._handle_approve(arg)
        elif cmd_type == 'deny':
            self._handle_deny(arg)
        elif cmd_type == 'status':
            self._handle_status(reply)
        elif cmd_type == 'custom':
            self._handle_custom_command(arg)

    def _is_our_email(self, message_id: str) -> bool:
        """Check if a message ID belongs to one of our sent emails."""
        # Check against all known email_thread_ids in sessions and requests
        for path in (self.state_path / "sessions").glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                if data.get("email_thread_id") == message_id:
                    return True
            except Exception:
                continue

        for path in (self.state_path / "requests").glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                if data.get("email_thread_id") == message_id:
                    return True
            except Exception:
                continue

        return False

    def _handle_approve(self, request_id: Optional[str]):
        """Handle approval command."""
        if request_id:
            request = self.state_manager.load_request(request_id)
        else:
            # Get latest pending request
            pending = self.state_manager.list_pending_requests()
            request = pending[0] if pending else None

        if not request:
            logger.warning("No pending request found to approve")
            return

        # Validate request
        if not request.is_pending():
            logger.warning(f"Request {request.id} is not pending")
            return

        # Verify screen hash
        current_hash = self.tmux.get_screen_hash(request.session_id)
        if current_hash != request.screen_hash:
            logger.warning(f"Screen hash mismatch for {request.id}, user may have already responded")
            return

        # Inject approval
        self.tmux.send_keys(request.session_id, 'y')
        request.status = 'approved'
        self.state_manager.save_request(request)
        logger.info(f"Approved request {request.id}")

    def _handle_deny(self, request_id: Optional[str]):
        """Handle deny command."""
        if request_id:
            request = self.state_manager.load_request(request_id)
        else:
            pending = self.state_manager.list_pending_requests()
            request = pending[0] if pending else None

        if not request or not request.is_pending():
            return

        current_hash = self.tmux.get_screen_hash(request.session_id)
        if current_hash != request.screen_hash:
            logger.warning(f"Screen hash mismatch for {request.id}")
            return

        self.tmux.send_keys(request.session_id, 'n')
        request.status = 'denied'
        self.state_manager.save_request(request)
        logger.info(f"Denied request {request.id}")

    def _handle_status(self, reply: dict):
        """Handle status query."""
        # Find active session
        # TODO: Implement session listing
        pass

    def _handle_custom_command(self, command: str):
        """Handle unrecognized command - DISABLED for safety."""
        # SECURITY: Custom command injection is disabled to prevent accidental
        # execution of arbitrary commands. If this feature is needed, add
        # proper validation and explicit user opt-in.
        logger.warning(f"Ignoring unrecognized command (custom injection disabled): {command[:50]}...")

    def _cleanup_expired_requests(self):
        """Remove expired request files."""
        # TODO: Implement based on retention policy
        pass
