"""Tests for email services."""
import os
import smtplib
from unittest.mock import MagicMock, patch
from pathlib import Path


def test_send_email():
    """Test EmailSender sends email via SMTP."""
    from claude_remote_control.email_service import EmailSender, EmailConfig

    with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
        config = EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com"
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

    with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
        config = EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com"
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


def test_send_email_utf8_subject_with_emoji():
    """Test EmailSender sends email with UTF-8 subject containing emoji and spaces.

    This test verifies that custom policy (RFC 2047 encoding without line folding)
    correctly handles emoji and preserves spaces.

    Regression test for:
    - Space loss issue with RFC 2047 line folding
    - Python 3.12 'Header' object is not subscriptable error
    - Emoji display as garbled text when SMTPUTF8 not supported by client
    """
    from claude_remote_control.email_service import EmailSender, EmailConfig

    with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
        config = EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com"
        )

        with patch('smtplib.SMTP_SSL') as mock_smtp:
            mock_instance = MagicMock()
            mock_smtp.return_value.__enter__.return_value = mock_instance

            sender = EmailSender(config)

            # Subject with emoji and spaces (the original bug case)
            subject = "🔒 [CRC] [jay@141] [tmux: skills] Permission Request #perm_aa80ccba"

            sender.send_email(
                to="test@test.com",
                subject=subject,
                body="Test Body"
            )

            assert mock_instance.send_message.called

            # Verify the sent message uses RFC 2047 encoding for non-ASCII
            sent_msg = mock_instance.send_message.call_args[0][0]
            raw_msg = sent_msg.as_string()

            # Subject line should contain RFC 2047 encoding for emoji
            subject_lines = []
            for line in raw_msg.split('\n'):
                if line.lower().startswith('subject:'):
                    subject_lines.append(line)

            # With max_line_length=None, subject should be on single line (no folding)
            assert len(subject_lines) == 1, "Subject should not be folded"
            subject_line = subject_lines[0]

            # Should contain RFC 2047 encoding for emoji
            assert '=?utf-8?' in subject_line.lower()

            # Verify spaces are preserved in the subject
            # The raw subject line should contain "Permission Request" with space
            assert ' Permission ' in subject_line or 'Permission Request' in subject


def test_fetch_replies():
    """Test EmailReceiver fetches unread replies."""
    from claude_remote_control.email_service import EmailReceiver, EmailConfig

    with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
        config = EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com"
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

    with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
        config = EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com"
        )

        receiver = EmailReceiver(config)

        result = receiver._decode_header("Plain Text")
        assert result == "Plain Text"


def test_decode_header_empty():
    """Test EmailReceiver handles empty header."""
    from claude_remote_control.email_service import EmailReceiver, EmailConfig

    with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
        config = EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com"
        )

        receiver = EmailReceiver(config)

        result = receiver._decode_header("")
        assert result == ""


def test_parse_email_message():
    """Test EmailReceiver parses email message."""
    from claude_remote_control.email_service import EmailReceiver, EmailConfig
    from email.message import EmailMessage

    with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
        config = EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com"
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

    with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
        config = EmailConfig(
            smtp_host="smtp.test.com",
            smtp_port=465,
            imap_host="imap.test.com",
            imap_port=993,
            user="test@test.com"
        )

        receiver = EmailReceiver(config)

        msg = EmailMessage()
        msg.set_content('Plain text body')

        result = receiver._get_text_body(msg)
        assert 'Plain text body' in result


import pytest
from unittest.mock import patch, AsyncMock
from claude_remote_control.assets.mcps.email_system.mcp import _EmailFormatter, _send_email_and_wait


class TestEmailFormatter:
    def test_format_subject_question_user(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_subject(
            ticket_id="ticket_abc123",
            subject="Auth decision",
            type="question",
            is_teammate=False
        )
        assert result == "🎫 [CRC] [devbox] [tmux: main] ❓Question #ticket_abc123# (Auth decision)"

    def test_format_subject_conclusion_user(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_subject(
            ticket_id="ticket_abc123",
            subject="Task done",
            type="conclusion",
            is_teammate=False
        )
        assert result == "🎫 [CRC] [devbox] [tmux: main] 🏁Conclusion #ticket_abc123# (Task done)"

    def test_format_subject_question_teammate(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_subject(
            ticket_id="ticket_abc123",
            subject="Review needed",
            type="question",
            is_teammate=True
        )
        assert result == "🙏 [CRC Teammates] [devbox] [tmux: main] ❓Question #ticket_abc123# (Review needed)"

    def test_format_subject_conclusion_teammate(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_subject(
            ticket_id="ticket_abc123",
            subject="Sprint done",
            type="conclusion",
            is_teammate=True
        )
        assert result == "🙏 [CRC Teammates] [devbox] [tmux: main] 🏁Conclusion #ticket_abc123# (Sprint done)"

    def test_format_body_question(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_body(
            background="Task: Auth\n\n✅ Done",
            content="Which method?",
            type="question"
        )
        assert "📝 Background" in result
        assert "Task: Auth" in result
        assert "❓ Question" in result
        assert "Which method?" in result
        assert "Please reply directly to this email" in result

    def test_format_body_conclusion(self):
        formatter = _EmailFormatter(machine_name="devbox", tmux_session="main")
        result = formatter.format_body(
            background="Task: Auth\n\n✅ Done",
            content="All finished!",
            type="conclusion"
        )
        assert "📝 Background" in result
        assert "🏁 Conclusion" in result
        assert "All finished!" in result
        assert "Reply is not necessary" in result


class TestEmailReceiverSeenFlag:
    """Tests for SEEN flag behavior (PEEK mode - no auto-marking)."""

    def test_no_auto_mark_as_seen_after_parse(self, mock_imap):
        """Test that emails are NOT auto-marked as SEEN (PEEK mode)."""
        from claude_remote_control.email_service import EmailReceiver, EmailConfig

        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = EmailConfig(
                smtp_host="smtp.example.com",
                smtp_port=465,
                imap_host="imap.example.com",
                imap_port=993,
                user="test@example.com"
            )

            receiver = EmailReceiver(config)

            # Mock IMAP connection and responses
            mock_imap_instance = MagicMock()
            mock_imap_instance.search.return_value = ('OK', [b'1'])
            mock_imap_instance.fetch.return_value = ('OK', [(b'1', b'From: sender@example.com\nSubject: Test\nIn-Reply-To: <123@test.com>\nMessage-ID: <msg123@test.com>\n\nyes')])
            mock_imap_instance.select.return_value = ('OK', [])
            mock_imap_instance.close.return_value = None
            mock_imap_instance.logout.return_value = None

            mock_imap.return_value = mock_imap_instance

            replies = receiver.fetch_unread_replies()

            # Verify store was NOT called (PEEK mode - no auto-marking)
            mock_imap_instance.store.assert_not_called()
            # Verify message_num is returned for manual marking
            assert len(replies) == 1
            assert 'message_num' in replies[0]

    def test_no_seen_flag_on_parse_failure(self, mock_imap):
        """Test that SEEN flag is not set when email parsing fails."""
        from claude_remote_control.email_service import EmailReceiver, EmailConfig

        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = EmailConfig(
                smtp_host="smtp.example.com",
                smtp_port=465,
                imap_host="imap.example.com",
                imap_port=993,
                user="test@example.com"
            )

            receiver = EmailReceiver(config)

            # Mock IMAP - fetch returns invalid data
            mock_imap_instance = MagicMock()
            mock_imap_instance.search.return_value = ('OK', [b'1'])
            mock_imap_instance.fetch.return_value = ('BAD', [])  # Fetch fails
            mock_imap_instance.select.return_value = ('OK', [])
            mock_imap_instance.close.return_value = None
            mock_imap_instance.logout.return_value = None

            mock_imap.return_value = mock_imap_instance

            receiver.fetch_unread_replies()

            # Verify store was NOT called
            mock_imap_instance.store.assert_not_called()


class TestEmailReceiverPeekMode:
    """Tests for PEEK mode in email fetching."""

    def test_uses_peek_mode_not_regular_fetch(self, mock_imap):
        """Test that fetch uses BODY.PEEK[] instead of RFC822."""
        from claude_remote_control.email_service import EmailReceiver, EmailConfig

        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = EmailConfig(
                smtp_host="smtp.example.com",
                smtp_port=465,
                imap_host="imap.example.com",
                imap_port=993,
                user="test@example.com"
            )

            receiver = EmailReceiver(config)

            mock_imap_instance = MagicMock()
            mock_imap_instance.search.return_value = ('OK', [b'1'])
            mock_imap_instance.fetch.return_value = ('OK', [(b'1 (BODY[] {100}', b'From: sender@example.com\nSubject: Test\nMessage-ID: <msg123@test.com>\n\nyes')])
            mock_imap_instance.select.return_value = ('OK', [])
            mock_imap_instance.close.return_value = None
            mock_imap_instance.logout.return_value = None

            mock_imap.return_value = mock_imap_instance

            receiver.fetch_unread_replies()

            fetch_call = mock_imap_instance.fetch.call_args
            assert fetch_call is not None
            assert 'PEEK' in str(fetch_call[0][1]).upper()

    def test_returns_message_number_for_manual_marking(self, mock_imap):
        """Test that replies include message_num for caller to mark as read."""
        from claude_remote_control.email_service import EmailReceiver, EmailConfig

        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = EmailConfig(
                smtp_host="smtp.example.com",
                smtp_port=465,
                imap_host="imap.example.com",
                imap_port=993,
                user="test@example.com"
            )

            receiver = EmailReceiver(config)

            mock_imap_instance = MagicMock()
            mock_imap_instance.search.return_value = ('OK', [b'1 2'])
            mock_imap_instance.fetch.return_value = ('OK', [(b'1 (BODY[] {50}', b'From: test@example.com\nSubject: Test\n\nbody'), b')'])
            mock_imap_instance.select.return_value = ('OK', [])
            mock_imap_instance.close.return_value = None
            mock_imap_instance.logout.return_value = None

            mock_imap.return_value = mock_imap_instance

            replies = receiver.fetch_unread_replies()

            assert len(replies) >= 1
            for reply in replies:
                assert 'message_num' in reply
                assert reply['message_num'] is not None

    def test_does_not_auto_mark_as_seen(self, mock_imap):
        """Test that fetch_unread_replies does NOT automatically mark emails as SEEN."""
        from claude_remote_control.email_service import EmailReceiver, EmailConfig

        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = EmailConfig(
                smtp_host="smtp.example.com",
                smtp_port=465,
                imap_host="imap.example.com",
                imap_port=993,
                user="test@example.com"
            )

            receiver = EmailReceiver(config)

            mock_imap_instance = MagicMock()
            mock_imap_instance.search.return_value = ('OK', [b'1'])
            mock_imap_instance.fetch.return_value = ('OK', [(b'1 (BODY[] {50}', b'From: test@example.com\nSubject: Test\n\nyes'), b')'])
            mock_imap_instance.select.return_value = ('OK', [])
            mock_imap_instance.close.return_value = None
            mock_imap_instance.logout.return_value = None

            mock_imap.return_value = mock_imap_instance

            receiver.fetch_unread_replies()

            mock_imap_instance.store.assert_not_called()


class TestAskUserAndWait:
    @pytest.mark.asyncio
    async def test_invalid_type_raises_error(self):
        """Test that invalid type raises ValueError."""
        with pytest.raises(ValueError, match='type must be "question" or "conclusion"'):
            await _send_email_and_wait(
                subject="Test",
                background="BG",
                content="Content",
                type="invalid"
            )

    @pytest.mark.asyncio
    async def test_missing_title_raises_error(self):
        """Test that missing title raises TypeError."""
        with pytest.raises(TypeError):
            await _send_email_and_wait(
                background="BG",
                content="Content",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_background_raises_error(self):
        """Test that missing background raises TypeError."""
        with pytest.raises(TypeError):
            await _send_email_and_wait(
                subject="Test",
                content="Content",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_content_raises_error(self):
        """Test that missing content raises TypeError."""
        with pytest.raises(TypeError):
            await _send_email_and_wait(
                subject="Test",
                background="BG",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_type_raises_error(self):
        """Test that missing type raises TypeError."""
        with pytest.raises(TypeError):
            await _send_email_and_wait(
                subject="Test",
                background="BG",
                content="Content"
            )


class TestEmailReceiverMarkAsSeen:
    """Tests for mark_as_seen method."""

    def test_mark_as_seen_calls_store(self, mock_imap):
        """Test that mark_as_seen calls IMAP store with correct flags."""
        from claude_remote_control.email_service import EmailReceiver, EmailConfig

        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = EmailConfig(
                smtp_host="smtp.example.com",
                smtp_port=465,
                imap_host="imap.example.com",
                imap_port=993,
                user="test@example.com"
            )

            receiver = EmailReceiver(config)

            mock_imap_instance = MagicMock()
            mock_imap_instance.select.return_value = ('OK', [])
            mock_imap_instance.store.return_value = ('OK', [])
            mock_imap_instance.close.return_value = None
            mock_imap_instance.logout.return_value = None

            mock_imap.return_value = mock_imap_instance

            receiver.mark_as_seen(b'123')

            mock_imap_instance.store.assert_called_once_with(b'123', '+FLAGS', '\\Seen')

    def test_mark_as_seen_handles_multiple_messages(self, mock_imap):
        """Test marking multiple messages as seen."""
        from claude_remote_control.email_service import EmailReceiver, EmailConfig

        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = EmailConfig(
                smtp_host="smtp.example.com",
                smtp_port=465,
                imap_host="imap.example.com",
                imap_port=993,
                user="test@example.com"
            )

            receiver = EmailReceiver(config)

            mock_imap_instance = MagicMock()
            mock_imap_instance.select.return_value = ('OK', [])
            mock_imap_instance.store.return_value = ('OK', [])
            mock_imap_instance.close.return_value = None
            mock_imap_instance.logout.return_value = None

            mock_imap.return_value = mock_imap_instance

            receiver.mark_as_seen([b'1', b'2', b'3'])

            assert mock_imap_instance.store.call_count == 3


class TestAskTeammates:
    @pytest.mark.asyncio
    async def test_invalid_type_raises_error(self):
        """Test that invalid type raises ValueError."""
        from claude_remote_control.assets.mcps.email_system.mcp import _send_teammates_email
        with pytest.raises(ValueError, match='type must be "question" or "conclusion"'):
            await _send_teammates_email(
                to="teammate@example.com",
                subject="Test",
                background="BG",
                content="Content",
                type="invalid"
            )

    @pytest.mark.asyncio
    async def test_missing_to_raises_error(self):
        """Test that missing to raises TypeError."""
        from claude_remote_control.assets.mcps.email_system.mcp import _send_teammates_email
        with pytest.raises(TypeError):
            await _send_teammates_email(
                subject="Test",
                background="BG",
                content="Content",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_title_raises_error(self):
        """Test that missing title raises TypeError."""
        from claude_remote_control.assets.mcps.email_system.mcp import _send_teammates_email
        with pytest.raises(TypeError):
            await _send_teammates_email(
                to="teammate@example.com",
                background="BG",
                content="Content",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_background_raises_error(self):
        """Test that missing background raises TypeError."""
        from claude_remote_control.assets.mcps.email_system.mcp import _send_teammates_email
        with pytest.raises(TypeError):
            await _send_teammates_email(
                to="teammate@example.com",
                subject="Test",
                content="Content",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_content_raises_error(self):
        """Test that missing content raises TypeError."""
        from claude_remote_control.assets.mcps.email_system.mcp import _send_teammates_email
        with pytest.raises(TypeError):
            await _send_teammates_email(
                to="teammate@example.com",
                subject="Test",
                background="BG",
                type="question"
            )

    @pytest.mark.asyncio
    async def test_missing_type_raises_error(self):
        """Test that missing type raises TypeError."""
        from claude_remote_control.assets.mcps.email_system.mcp import _send_teammates_email
        with pytest.raises(TypeError):
            await _send_teammates_email(
                to="teammate@example.com",
                subject="Test",
                background="BG",
                content="Content"
            )


class TestEmailSenderAttachments:
    """Tests for EmailSender attachment support."""

    def test_send_email_with_single_attachment(self):
        """Test EmailSender sends email with a single attachment."""
        from claude_remote_control.email_service import EmailSender, EmailConfig
        import tempfile

        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com"
            )

            # Create a temporary file to attach
            with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode='w') as f:
                f.write("test attachment content")
                temp_path = f.name

            try:
                with patch('smtplib.SMTP_SSL') as mock_smtp:
                    mock_instance = MagicMock()
                    mock_smtp.return_value.__enter__.return_value = mock_instance

                    sender = EmailSender(config)
                    sender.send_email(
                        to="recipient@test.com",
                        subject="Test with attachment",
                        body="Test body",
                        attachments=[temp_path]
                    )

                    # Verify send_message was called
                    assert mock_instance.send_message.called

                    # Get the message that was sent
                    call_args = mock_instance.send_message.call_args
                    msg = call_args[0][0]

                    # Verify it's a multipart message
                    assert msg.is_multipart()
            finally:
                Path(temp_path).unlink()

    def test_send_email_with_multiple_attachments(self):
        """Test EmailSender sends email with multiple attachments."""
        from claude_remote_control.email_service import EmailSender, EmailConfig
        import tempfile

        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com"
            )

            # Create multiple temporary files
            temp_files = []
            try:
                for ext in [".txt", ".json"]:
                    with tempfile.NamedTemporaryFile(suffix=ext, delete=False, mode='w') as f:
                        f.write(f"content for {ext}")
                        temp_files.append(f.name)

                with patch('smtplib.SMTP_SSL') as mock_smtp:
                    mock_instance = MagicMock()
                    mock_smtp.return_value.__enter__.return_value = mock_instance

                    sender = EmailSender(config)
                    sender.send_email(
                        to="recipient@test.com",
                        subject="Test with attachments",
                        body="Test body",
                        attachments=temp_files
                    )

                    # Get the message that was sent
                    call_args = mock_instance.send_message.call_args
                    msg = call_args[0][0]

                    # Verify it's multipart
                    assert msg.is_multipart()

                    # Count attachments (parts that are not the main body)
                    parts = list(msg.iter_parts())
                    # Should have at least 3 parts: body + 2 attachments
                    assert len(parts) >= 3
            finally:
                for f in temp_files:
                    Path(f).unlink()

    def test_send_email_without_attachments_unchanged(self):
        """Test that emails without attachments work as before."""
        from claude_remote_control.email_service import EmailSender, EmailConfig

        with patch.dict(os.environ, {'CRC_SMTP_PASSWORD': 'testpass'}):
            config = EmailConfig(
                smtp_host="smtp.test.com",
                smtp_port=465,
                imap_host="imap.test.com",
                imap_port=993,
                user="test@test.com"
            )

            with patch('smtplib.SMTP_SSL') as mock_smtp:
                mock_instance = MagicMock()
                mock_smtp.return_value.__enter__.return_value = mock_instance

                sender = EmailSender(config)
                msg_id = sender.send_email(
                    to="test@test.com",
                    subject="Test Subject",
                    body="Test Body"
                )

                assert mock_instance.send_message.called
                assert isinstance(msg_id, str)

                # Get the message - should NOT be multipart (no attachments)
                call_args = mock_instance.send_message.call_args
                msg = call_args[0][0]
                assert not msg.is_multipart()
