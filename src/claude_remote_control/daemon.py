import time
import signal
import logging
from pathlib import Path
from typing import Optional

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

    def start(self):
        """Start the daemon main loop."""
        self.running = True
        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)

        logger.info("Daemon started")

        while self.running:
            try:
                self._poll_and_process()
            except Exception as e:
                logger.error(f"Error in main loop: {e}")

            time.sleep(self.config.poll_interval)

    def stop(self):
        """Stop the daemon."""
        self.running = False
        logger.info("Daemon stopping")

    def _handle_signal(self, signum, frame):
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
        from_addr = reply.get('from', '')

        # Verify sender
        if from_addr not in self.config.trusted_senders:
            logger.warning(f"Ignoring reply from untrusted sender: {from_addr}")
            return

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
        """Handle custom command injection."""
        # Get current session and inject command
        session = self.tmux.get_current_session()
        if session:
            self.tmux.send_keys(session, command)
            logger.info(f"Injected command: {command}")

    def _cleanup_expired_requests(self):
        """Remove expired request files."""
        # TODO: Implement based on retention policy
        pass
