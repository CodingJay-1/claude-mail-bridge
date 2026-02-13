import subprocess
import hashlib
from typing import Optional


class TmuxController:
    def __init__(self):
        pass

    def get_current_session(self) -> Optional[str]:
        result = subprocess.run(
            ['tmux', 'display-message', '-p', '#{session_name}'],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            return result.stdout.strip()
        return None

    def send_keys(self, session: str, keys: str, enter: bool = True) -> bool:
        cmd = ['tmux', 'send-keys', '-t', session, keys]
        if enter:
            cmd.append('Enter')

        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0

    def capture_pane(self, session: str, lines: int = 10) -> str:
        result = subprocess.run(
            ['tmux', 'capture-pane', '-t', session, '-p', '-S', f'-{lines}'],
            capture_output=True,
            text=True
        )
        return result.stdout

    def get_screen_hash(self, session: str, lines: int = 10) -> str:
        output = self.capture_pane(session, lines)
        top_lines = '\n'.join(output.strip().split('\n')[:lines])
        return hashlib.sha256(top_lines.encode()).hexdigest()
