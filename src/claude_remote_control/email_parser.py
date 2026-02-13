import re
from typing import Tuple, Optional


def parse_reply_content(raw_body: str) -> str:
    """Clean email reply content by removing quotes and signatures."""
    lines = raw_body.strip().split('\n')
    cleaned_lines = []
    in_quote = False

    for line in lines:
        # Stop at signature separator (standard email signature marker)
        # Also handle QQ mail style: "------------------ 原始邮件 ------------------"
        stripped = line.strip()
        if stripped == '--' or stripped.startswith('-- ') or re.match(r'^-{3,}', stripped):
            break

        # Stop at QQ mail "原始邮件" separator
        if '原始邮件' in stripped or 'Original Message' in stripped:
            break

        # Stop at quoted content (email client added)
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
