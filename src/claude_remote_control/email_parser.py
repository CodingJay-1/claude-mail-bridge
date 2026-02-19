import re
import html
from typing import Tuple, Optional


def parse_reply_content(raw_body: str) -> str:
    """Clean email reply content by removing quotes and signatures."""
    # Step 1: Decode HTML entities
    text = html.unescape(raw_body)

    # Step 2: Normalize line endings (\r\n -> \n)
    text = text.replace('\r\n', '\n').replace('\r', '\n')

    # Step 3: Normalize non-breaking spaces (&nbsp; -> space)
    text = text.replace('\xa0', ' ')

    lines = text.strip().split('\n')
    cleaned_lines = []
    in_quote = False

    for line in lines:
        stripped = line.strip()

        # Stop at signature separator (standard email signature marker)
        if stripped == '--' or stripped.startswith('-- ') or re.match(r'^-{3,}', stripped):
            break

        # Stop at QQ mail "原始邮件" separator
        if '原始邮件' in stripped or 'Original Message' in stripped:
            break

        # Stop at Gmail/iCloud "On ... wrote:" quote header
        if re.match(r'^On .* wrote:', line, re.IGNORECASE):
            in_quote = True

        if in_quote:
            continue

        # Skip lines that start with > (quote marker)
        if line.startswith('>'):
            continue

        cleaned_lines.append(line)

    return '\n'.join(cleaned_lines).strip()


def extract_command(content: str) -> Tuple[str, Optional[str]]:
    """Extract command type and argument from cleaned content.

    Priority: no > yes > always > mail_me

    Returns:
        Tuple of (command_type, argument)
        - 'no', None
        - 'yes', None
        - 'always', None
        - 'mail_me', None
        - 'unknown', original_content (for unrecognized input)
    """
    content_lower = content.lower().strip()

    # Priority order: no > yes > always > mail_me
    if 'no' in content_lower:
        return 'no', None

    if 'yes' in content_lower:
        return 'yes', None

    if 'always' in content_lower:
        return 'always', None

    if 'mail me' in content_lower:
        return 'mail_me', None

    # Unrecognized content
    return 'unknown', content


def extract_batch_commands(content: str) -> list[str]:
    """Extract multiple commands from batch reply content.

    Supports space, comma (English/Chinese) as delimiters.

    Examples:
        "yes yes no" → ['yes', 'yes', 'no']
        "yes,no,yes" → ['yes', 'no', 'yes']
        "yes，no"    → ['yes', 'no']  (Chinese comma)
        "yes"        → ['yes']
        "no always"  → ['no', 'always']

    Returns:
        List of commands. Empty list if no valid commands found.
    """
    import re

    content_lower = content.lower().strip()

    # Split by space, English comma, Chinese comma
    # First normalize: replace Chinese comma with space+comma+space
    normalized = re.sub(r'[，,]', ' ', content_lower)
    # Split by whitespace
    tokens = normalized.split()

    valid_commands = []
    for token in tokens:
        token = token.strip()
        if token in ('yes', 'no', 'always', 'mail_me', 'mail'):
            # Normalize 'mail' to 'mail_me'
            if token == 'mail':
                token = 'mail_me'
            valid_commands.append(token)

    return valid_commands


def classify_reply(content: str) -> tuple[str, list[str]]:
    """Classify reply content and extract commands.

    Returns:
        Tuple of (reply_type, commands)
        - reply_type: 'single' or 'batch'
        - commands: list of extracted commands
    """
    commands = extract_batch_commands(content)

    if not commands:
        return 'unknown', []

    if len(commands) == 1:
        return 'single', commands

    return 'batch', commands


def parse_teammates_subject(subject: str) -> Optional[dict]:
    """Parse teammates email subject to extract ticket_id, machine_id, tmux_session.

    Expected format: 🙏 [External CRC] [machine_id] [tmux: session_name] Question#ticket_xxx

    Returns:
        dict with keys: ticket_id, machine_id, tmux_session
        None if format doesn't match
    """
    import re

    # Pattern: 🙏 [External CRC] [machine] [tmux: session] Question#ticket
    pattern = r'🙏 \[External CRC\] \[([^\]]+)\] \[tmux:\s+([^\]]+)\] Question#([a-z0-9_]+)'
    match = re.search(pattern, subject, re.IGNORECASE)

    if not match:
        return None

    return {
        "ticket_id": match.group(3),
        "machine_id": match.group(1),
        "tmux_session": match.group(2)
    }
