"""Email services for SMTP sending and IMAP receiving."""
from email.message import EmailMessage
from email.policy import EmailPolicy
import smtplib
import ssl
import imaplib
import email
from email.header import decode_header, make_header
from email.utils import make_msgid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional
from pathlib import Path
import mimetypes
import time
import uuid
import os

# Custom policy: RFC 2047 encoding with high max_line_length to prevent folding
# This prevents space loss when mail clients parse folded subject lines
# RFC 5322 allows up to 998 characters per line
_EMAIL_POLICY = EmailPolicy(max_line_length=998)


@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    imap_host: str
    imap_port: int
    user: str

    @property
    def password(self) -> str:
        """Get password from environment variable.

        Raises:
            ValueError: If CRC_SMTP_PASSWORD environment variable is not set
        """
        password = os.environ.get('CRC_SMTP_PASSWORD')
        if not password:
            raise ValueError(
                "CRC_SMTP_PASSWORD environment variable is not set. "
                "Please set it in your shell: export CRC_SMTP_PASSWORD='your_password'"
            )
        return password


class EmailSender:
    """Sends emails via SMTP and retrieves actual Message-ID from IMAP."""

    def __init__(self, config: EmailConfig):
        self.config = config

    def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        in_reply_to: Optional[str] = None,
        attachments: Optional[list[str]] = None
    ) -> str:
        """Send an email and return the Message-ID.

        We generate our own Message-ID to avoid relying on IMAP Sent folder sync.
        QQ Mail sometimes has delays or issues with IMAP sync.

        Args:
            to: Recipient email address
            subject: Email subject
            body: Email body text
            in_reply_to: Message-ID to reply to (for threading)
            attachments: Optional list of file paths to attach

        Returns:
            Message-ID of sent email
        """
        # Use custom policy: RFC 2047 encoding without line folding
        # This prevents space loss when mail clients parse folded subject lines
        msg = EmailMessage(policy=_EMAIL_POLICY)
        msg['From'] = self.config.user
        msg['To'] = to
        msg['Subject'] = subject

        # Generate our own Message-ID using UUID
        # Format: <uuid@domain>
        msg_id = make_msgid(domain=self.config.user.split('@')[1] if '@' in self.config.user else 'local')
        msg['Message-ID'] = msg_id

        if in_reply_to:
            msg['In-Reply-To'] = in_reply_to
            msg['References'] = in_reply_to

        # Handle attachments
        if attachments:
            # Create multipart message with body and attachments
            msg.set_content(body)

            for attachment_path in attachments:
                path = Path(attachment_path)
                if not path.exists():
                    continue

                # Detect MIME type
                mime_type, encoding = mimetypes.guess_type(str(path))
                if mime_type is None:
                    mime_type = 'application/octet-stream'
                maintype, subtype = mime_type.split('/', 1)

                # Read file content
                with open(path, 'rb') as f:
                    file_data = f.read()

                # Add attachment
                filename = path.name
                msg.add_attachment(
                    file_data,
                    maintype=maintype,
                    subtype=subtype,
                    filename=filename
                )
        else:
            # No attachments - simple text email
            msg.set_content(body)

        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(
            self.config.smtp_host,
            self.config.smtp_port,
            context=context
        ) as server:
            server.login(self.config.user, self.config.password)
            server.send_message(msg)

        return msg_id

    def send_teammates_email(
        self,
        to: str,
        question: str,
        context: Optional[str] = None,
        machine_id: str = "",
        tmux_session: str = "",
        title: str = ""
    ) -> str:
        """Send email to teammate.

        Args:
            to: Recipient email
            question: The question/content to send
            context: Background context (optional)
            machine_id: Machine name for subject
            tmux_session: Tmux session name for subject
            title: Email title (AI-generated summary)

        Returns:
            Message-ID of sent email
        """
        # Format subject: 🙏 [CRC Teammates] [{machine_id}] [tmux: {tmux_session}] "{title}"
        subject = f"🙏 [CRC Teammates] [{machine_id}] [tmux: {tmux_session}] \"{title}\""

        # Format body
        parts = []
        if context:
            parts.append("## Background")
            parts.append(context)
            parts.append("")

        parts.append("## Question")
        parts.append(question)
        parts.append("")
        parts.append("---")
        parts.append("This is a notification email. No reply needed.")

        body = "\n".join(parts)

        # Send email
        return self.send_email(to=to, subject=subject, body=body)

    def _get_sent_message_id(self, subject: str, retries: int = 5, delay: float = 2.0) -> str:
        """Get Message-ID of recently sent email from IMAP Sent folder."""
        context = ssl.create_default_context()

        for attempt in range(retries):
            try:
                imap = imaplib.IMAP4_SSL(
                    self.config.imap_host,
                    self.config.imap_port,
                    ssl_context=context
                )
                imap.login(self.config.user, self.config.password)

                # Try common Sent folder names
                sent_folders = ['Sent', 'INBOX.Sent', 'Sent Messages', '&XfJT0ZAB-']
                found_folder = None

                for folder in sent_folders:
                    try:
                        status, _ = imap.select(f'"{folder}"', readonly=True)
                        if status == 'OK':
                            found_folder = folder
                            break
                    except:
                        continue

                if not found_folder:
                    imap.logout()
                    continue

                # Search for recent emails and match by subject
                since_date = (datetime.now() - timedelta(days=1)).strftime("%d-%b-%Y")
                status, messages = imap.search(None, 'ALL', f'SINCE {since_date}')

                if status == 'OK' and messages[0]:
                    msg_nums = messages[0].split()
                    for msg_num in reversed(msg_nums[-20:]):
                        status, data = imap.fetch(msg_num, '(BODY[HEADER.FIELDS (MESSAGE-ID SUBJECT)])')
                        if status == 'OK':
                            header_data = data[0][1].decode('utf-8', errors='ignore')
                            header_subject = ""
                            msg_id = ""
                            for line in header_data.split('\n'):
                                line_lower = line.lower()
                                if line_lower.startswith('subject:'):
                                    raw_subject = line.split(':', 1)[1].strip()
                                    header_subject = self._decode_subject(raw_subject)
                                elif line_lower.startswith('message-id:'):
                                    msg_id = line.split(':', 1)[1].strip()

                            if subject in header_subject or header_subject in subject:
                                imap.logout()
                                return msg_id

                imap.logout()

            except Exception as e:
                pass  # Silent fail, will retry

            if attempt < retries - 1:
                time.sleep(delay)

        return ""

    def _decode_subject(self, subject: str) -> str:
        """Decode encoded subject header (handles mixed encoded/plain text)."""
        if not subject:
            return ""
        try:
            # make_header properly handles mixed encoded and plain text
            return str(make_header(decode_header(subject)))
        except:
            return subject


class EmailReceiver:
    """Receives emails via IMAP."""

    def __init__(self, config: EmailConfig):
        self.config = config

    def fetch_unread_replies(self, since_uid: Optional[str] = None) -> list[dict]:
        """Fetch unread email replies using PEEK mode.

        Uses BODY.PEEK[] to read content without marking as SEEN.
        Returns message_num in each reply for caller to mark as read later.
        """
        replies = []
        context = ssl.create_default_context()

        import sys
        if sys.version_info >= (3, 12):
            imap = imaplib.IMAP4_SSL(
                self.config.imap_host,
                self.config.imap_port,
                ssl_context=context
            )
        else:
            imap = imaplib.IMAP4_SSL(
                self.config.imap_host,
                self.config.imap_port
            )

        try:
            imap.login(self.config.user, self.config.password)
            imap.select('INBOX')

            # Search for unread messages from last 1 day
            since_date = (datetime.now() - timedelta(days=1)).strftime("%d-%b-%Y")
            status, messages = imap.search(None, 'UNSEEN', f'SINCE {since_date}')
            if status != 'OK':
                return replies

            for num in messages[0].split():
                # Use BODY.PEEK[] to read without marking as SEEN
                status, data = imap.fetch(num, '(BODY.PEEK[])')
                if status != 'OK':
                    continue

                raw_email = data[0][1]
                msg = email.message_from_bytes(raw_email)

                # Extract relevant info
                reply = self._parse_email(msg)
                if reply:
                    # Add message number for later marking
                    reply['message_num'] = num
                    replies.append(reply)
                    # NOTE: Do NOT mark as SEEN here - let caller decide

        finally:
            try:
                imap.close()
            except:
                pass
            try:
                imap.logout()
            except:
                pass

        return replies

    def _parse_email(self, msg) -> Optional[dict]:
        """Parse email message into dict."""
        from_addr = email.utils.parseaddr(msg['From'])[1]
        subject = self._decode_header(msg['Subject'])
        in_reply_to = msg.get('In-Reply-To', '')
        message_id = msg.get('Message-ID', '')

        # Get body
        body = self._get_text_body(msg)

        return {
            'from': from_addr,
            'subject': subject,
            'body': body,
            'in_reply_to': in_reply_to,
            'message_id': message_id
        }

    def _decode_header(self, header) -> str:
        """Decode email header."""
        if not header:
            return ''
        decoded = decode_header(header)
        parts = []
        for content, charset in decoded:
            if isinstance(content, bytes):
                parts.append(content.decode(charset or 'utf-8', errors='ignore'))
            else:
                parts.append(content)
        return ''.join(parts)

    def _get_text_body(self, msg) -> str:
        """Extract plain text body from email."""
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == 'text/plain':
                    payload = part.get_payload(decode=True)
                    return payload.decode('utf-8', errors='ignore') if payload else ''
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                return payload.decode('utf-8', errors='ignore')
        return ''

    def mark_as_seen(self, message_nums) -> bool:
        """Mark specific messages as SEEN.

        Args:
            message_nums: Single message number (bytes) or list of message numbers

        Returns:
            True if successful, False otherwise
        """
        if isinstance(message_nums, (bytes, str)):
            message_nums = [message_nums]

        if not message_nums:
            return True

        context = ssl.create_default_context()

        import sys
        if sys.version_info >= (3, 12):
            imap = imaplib.IMAP4_SSL(
                self.config.imap_host,
                self.config.imap_port,
                ssl_context=context
            )
        else:
            imap = imaplib.IMAP4_SSL(
                self.config.imap_host,
                self.config.imap_port
            )

        try:
            imap.login(self.config.user, self.config.password)
            imap.select('INBOX')

            for num in message_nums:
                imap.store(num, '+FLAGS', '\\Seen')

            return True

        except Exception as e:
            return False

        finally:
            try:
                imap.close()
            except:
                pass
            try:
                imap.logout()
            except:
                pass
