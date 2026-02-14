"""Email services for SMTP sending and IMAP receiving."""
from email.message import EmailMessage
import smtplib
import ssl
import imaplib
import email
from email.header import decode_header, make_header
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional
import time


@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    imap_host: str
    imap_port: int
    user: str
    password: str


class EmailSender:
    """Sends emails via SMTP and retrieves actual Message-ID from IMAP."""

    def __init__(self, config: EmailConfig):
        self.config = config

    def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        in_reply_to: Optional[str] = None
    ) -> str:
        """Send an email and return the ACTUAL message ID from IMAP Sent folder."""
        msg = EmailMessage()
        msg['From'] = self.config.user
        msg['To'] = to
        msg['Subject'] = subject
        msg.set_content(body)

        # Don't generate Message-ID - let email provider generate it
        # We'll retrieve the actual ID from IMAP Sent folder

        if in_reply_to:
            msg['In-Reply-To'] = in_reply_to
            msg['References'] = in_reply_to

        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(
            self.config.smtp_host,
            self.config.smtp_port,
            context=context
        ) as server:
            server.login(self.config.user, self.config.password)
            server.send_message(msg)

        # Get actual Message-ID from IMAP Sent folder
        # Wait a bit for the email to sync to IMAP
        time.sleep(2)
        actual_msg_id = self._get_sent_message_id(subject)
        return actual_msg_id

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
        """Fetch unread email replies."""
        replies = []
        context = ssl.create_default_context()

        # Python 3.12+ uses ssl_context parameter, older versions use context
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
                status, data = imap.fetch(num, '(RFC822)')
                if status != 'OK':
                    continue

                raw_email = data[0][1]
                msg = email.message_from_bytes(raw_email)

                # Extract relevant info
                reply = self._parse_email(msg)
                if reply:
                    replies.append(reply)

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
