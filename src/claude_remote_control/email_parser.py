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
    """
    Extract command from cleaned email content.
    Returns (command_type, argument)
    """
    content_lower = content.lower()

    # Check for keywords
    if 'always' in content_lower:
        match = re.search(r'#(\w+)', content)
        return ('always', match.group(1) if match else None)

    if 'approve' in content_lower:
        match = re.search(r'#(\w+)', content)
        return ('approve', match.group(1) if match else None)

    if 'deny' in content_lower:
        match = re.search(r'#(\w+)', content)
        return ('deny', match.group(1) if match else None)

    if 'status' in content_lower:
        return ('status', None)

    # Default: treat as custom command
    return ('custom', content)
