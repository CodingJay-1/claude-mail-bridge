from claude_remote_control.email_parser import parse_reply_content, extract_command


def test_parse_reply_content_strips_quote():
    raw_body = """approve

On Thu, Feb 13, 2025 at 3:00 PM, Claude <noreply@claude.com> wrote:
> [Claude Code] 权限请求 #perm_abc123
> ...
--
Sent from my iPhone"""

    cleaned = parse_reply_content(raw_body)
    assert cleaned == "approve"


def test_parse_reply_content_plain():
    raw_body = "approve"
    cleaned = parse_reply_content(raw_body)
    assert cleaned == "approve"


def test_extract_command_approve():
    content = "please approve this request"
    cmd = extract_command(content)
    assert cmd == ("approve", None)


def test_extract_command_status():
    content = "what is the status?"
    cmd = extract_command(content)
    assert cmd == ("status", None)


def test_extract_command_deny():
    content = "deny this"
    cmd = extract_command(content)
    assert cmd == ("deny", None)


def test_extract_command_custom():
    content = "continue with the login feature"
    cmd = extract_command(content)
    assert cmd == ("custom", "continue with the login feature")


def test_extract_command_always():
    content = "always approve"
    cmd = extract_command(content)
    assert cmd == ("always", None)


def test_extract_command_with_id():
    content = "approve #perm_abc123"
    cmd = extract_command(content)
    assert cmd == ("approve", "perm_abc123")


def test_parse_removes_signature():
    raw_body = """command here

--
Best regards,
User"""
    cleaned = parse_reply_content(raw_body)
    assert cleaned == "command here"


def test_parse_removes_gt_lines():
    raw_body = """my command

> quoted line 1
> quoted line 2"""
    cleaned = parse_reply_content(raw_body)
    assert cleaned == "my command"
