"""Test teammates email parsing functionality."""


def test_parse_teammates_email_subject():
    from claude_remote_control.email_parser import parse_teammates_subject
    subject = "🙏 [External CRC] [my-machine] [tmux: session_123] Question#ticket_abc123"
    result = parse_teammates_subject(subject)
    assert result["ticket_id"] == "ticket_abc123"
    assert result["machine_id"] == "my-machine"
    assert result["tmux_session"] == "session_123"


def test_parse_teammates_email_subject_invalid():
    from claude_remote_control.email_parser import parse_teammates_subject
    subject = "Invalid subject"
    result = parse_teammates_subject(subject)
    assert result is None
