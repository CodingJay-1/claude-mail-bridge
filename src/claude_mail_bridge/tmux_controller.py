import subprocess
import hashlib
import time
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class TmuxController:
    def __init__(self):
        pass

    def get_current_session(self) -> Optional[str]:
        """Get current tmux session name."""
        result = subprocess.run(
            ['tmux', 'display-message', '-p', '#{session_name}'],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            return result.stdout.strip()
        return None

    def get_current_session_id(self) -> Optional[str]:
        """Get current tmux session id (e.g., $35)."""
        result = subprocess.run(
            ['tmux', 'display-message', '-p', '#{session_id}'],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            return result.stdout.strip()
        return None

    def send_keys(self, session: str, keys: str, enter: bool = True) -> bool:
        # First send the text
        cmd = ['tmux', 'send-keys', '-t', session, keys]
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            logger.error(f"send_keys failed to send text: {result.stderr}")
            return False

        if enter:
            # Add a small delay before sending Enter to ensure the program
            # is ready to receive it. Without this delay, claude CLI interprets
            # Enter as newline instead of submit.
            time.sleep(0.1)

            cmd_enter = ['tmux', 'send-keys', '-t', session, 'Enter']
            result = subprocess.run(cmd_enter, capture_output=True, text=True)

            if result.returncode != 0:
                logger.error(f"send_keys failed to send Enter: {result.stderr}")
                return False

        return True

    def capture_pane(self, session: str, lines: int = 10) -> str:
        result = subprocess.run(
            ['tmux', 'capture-pane', '-t', session, '-p', '-S', f'-{lines}'],
            capture_output=True,
            text=True
        )
        return result.stdout

    def get_screen_hash(self, session: str, lines: int = 11) -> str:
        """Get hash of screen content, skipping first line to avoid dynamic content."""
        output = self.capture_pane(session, lines)
        all_lines = output.strip().split('\n')
        # Skip first line, take next 10 lines (lines 2-11)
        content_lines = all_lines[1:11]
        return hashlib.sha256('\n'.join(content_lines).encode()).hexdigest()
