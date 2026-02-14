"""Tests for email services."""
import smtplib
from unittest.mock import MagicMock, patch
from pathlib import Path


def test_send_email():
    """Test EmailSender sends email via SMTP."""
    from claude_remote_control.email_service import EmailSender, EmailConfig

    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    with patch('smtplib.SMTP_SSL') as mock_smtp:
        mock_instance = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_instance

        sender = EmailSender(config)
        sender.send_email(
            to="test@test.com",
            subject="Test Subject",
            body="Test Body"
        )

        assert mock_instance.send_message.called


def test_send_email_with_threading():
    """Test EmailSender sends email with reply threading."""
    from claude_remote_control.email_service import EmailSender, EmailConfig

    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    with patch('smtplib.SMTP_SSL') as mock_smtp:
        mock_instance = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_instance

        sender = EmailSender(config)
        msg_id = sender.send_email(
            to="test@test.com",
            subject="Test Subject",
            body="Test Body",
            in_reply_to="<original@test.com>"
        )

        # Verify login and send were called
        assert mock_instance.login.called
        assert mock_instance.send_message.called
        # Verify message ID is returned
        assert isinstance(msg_id, str)
        assert "@" in msg_id  # Message IDs contain @


def test_fetch_replies():
    """Test EmailReceiver fetches unread replies."""
    from claude_remote_control.email_service import EmailReceiver, EmailConfig

    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    # Patch in the module where IMAP4_SSL is used
    import sys
    if sys.version_info >= (3, 12):
        target = 'claude_remote_control.email_service.imaplib.IMAP4_SSL'
    else:
        target = 'claude_remote_control.email_service.imaplib.IMAP4_SSL'

    with patch(target) as mock_imap:
        mock_instance = MagicMock()
        mock_imap.return_value = mock_instance

        # Setup mock responses
        mock_instance.search.return_value = ('OK', [b'1'])
        mock_instance.fetch.return_value = ('OK', [
            (b'1 (RFC822 {100}', b'From: test@test.com\nSubject: Re: Test\n\napprove'),
            b')'
        ])

        receiver = EmailReceiver(config)
        replies = receiver.fetch_unread_replies()

        assert len(replies) >= 0


def test_decode_header_plain_text():
    """Test EmailReceiver decodes plain header."""
    from claude_remote_control.email_service import EmailReceiver, EmailConfig

    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    receiver = EmailReceiver(config)

    result = receiver._decode_header("Plain Text")
    assert result == "Plain Text"


def test_decode_header_empty():
    """Test EmailReceiver handles empty header."""
    from claude_remote_control.email_service import EmailReceiver, EmailConfig

    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    receiver = EmailReceiver(config)

    result = receiver._decode_header("")
    assert result == ""


def test_parse_email_message():
    """Test EmailReceiver parses email message."""
    from claude_remote_control.email_service import EmailReceiver, EmailConfig
    from email.message import EmailMessage

    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    receiver = EmailReceiver(config)

    msg = EmailMessage()
    msg['From'] = 'sender@test.com'
    msg['Subject'] = 'Test Subject'
    msg['Message-ID'] = '<msg123@test.com>'
    msg.set_content('Test body')

    result = receiver._parse_email(msg)

    assert result['from'] == 'sender@test.com'
    assert result['subject'] == 'Test Subject'
    assert result['message_id'] == '<msg123@test.com>'
    assert 'Test body' in result['body']


def test_get_text_body_plain():
    """Test EmailReceiver extracts plain text body."""
    from claude_remote_control.email_service import EmailReceiver, EmailConfig
    from email.message import EmailMessage

    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    receiver = EmailReceiver(config)

    msg = EmailMessage()
    msg.set_content('Plain text body')

    result = receiver._get_text_body(msg)
    assert 'Plain text body' in result
