from claude_remote_control.email_parser import parse_reply_content, extract_command


def test_parse_reply_content_strips_quote():
    raw_body = """yes

On Thu, Feb 13, 2025 at 3:00 PM, Claude <noreply@claude.com> wrote:
> [Claude Code] 权限请求 #perm_abc123
> ...
--
Sent from my iPhone"""

    cleaned = parse_reply_content(raw_body)
    assert cleaned == "yes"


def test_parse_reply_content_plain():
    raw_body = "yes"
    cleaned = parse_reply_content(raw_body)
    assert cleaned == "yes"


def test_extract_command_yes():
    """Test that 'yes' keyword is extracted correctly."""
    content = "yes"
    cmd = extract_command(content)
    assert cmd == ("yes", None)


def test_extract_command_yes_with_context():
    """Test that 'yes' is extracted from a sentence."""
    content = "Yes, please proceed"
    cmd = extract_command(content)
    assert cmd == ("yes", None)


def test_extract_command_no():
    """Test that 'no' keyword is extracted correctly."""
    content = "no"
    cmd = extract_command(content)
    assert cmd == ("no", None)


def test_extract_command_no_with_context():
    """Test that 'no' is extracted from a sentence."""
    content = "No, don't do that"
    cmd = extract_command(content)
    assert cmd == ("no", None)


def test_extract_command_priority_no_over_yes():
    """Test that 'no' has higher priority than 'yes'."""
    content = "no yes"
    cmd = extract_command(content)
    assert cmd == ("no", None)


def test_extract_command_priority_no_over_always():
    """Test that 'no' has highest priority."""
    content = "always no"
    cmd = extract_command(content)
    assert cmd == ("no", None)


def test_extract_command_priority_yes_over_always():
    """Test that 'yes' has higher priority than 'always'."""
    content = "always yes"
    cmd = extract_command(content)
    assert cmd == ("yes", None)


def test_extract_command_always():
    content = "always approve this"
    cmd = extract_command(content)
    assert cmd == ("always", None)


def test_extract_command_unknown():
    """Test that unrecognized content returns 'unknown'"""
    content = "continue with the login feature"
    cmd = extract_command(content)
    assert cmd == ("unknown", "continue with the login feature")


def test_extract_command_unknown_chinese():
    """Test that Chinese unrecognized content returns 'unknown'"""
    content = "好的，继续"
    cmd = extract_command(content)
    assert cmd == ("unknown", "好的，继续")


def test_extract_command_unknown_english():
    """Test that English unrecognized content returns 'unknown'"""
    content = "looks good"
    cmd = extract_command(content)
    assert cmd == ("unknown", "looks good")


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


def test_extract_command_mail_me():
    """Test that 'mail me' is extracted correctly."""
    content = "mail me"
    cmd = extract_command(content)
    assert cmd == ("mail_me", None)


def test_extract_command_mail_me_with_context():
    """Test that 'mail me' is extracted from a sentence."""
    content = "please mail me about this"
    cmd = extract_command(content)
    assert cmd == ("mail_me", None)


def test_extract_command_priority_no_over_mail_me():
    """Test that 'no' has higher priority than 'mail me'."""
    content = "no mail me"
    cmd = extract_command(content)
    assert cmd == ("no", None)
