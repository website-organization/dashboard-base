import hashlib
import json
import re
from email import policy
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import format_datetime
from html import escape

from app.mail_errors import MailContextUnavailable


def email_address(value):
    try:
        if not isinstance(value, str) or len(value) > 254 or any(ord(character) < 32 for character in value):
            raise ValueError()
        value = value.strip()
        value.encode("ascii")
        address = Address(addr_spec=value)
        if not address.username or not address.domain or address.addr_spec != value:
            raise ValueError()
        return value
    except (ValueError, HeaderParseError, UnicodeError):
        raise MailContextUnavailable("Eine eindeutige gültige E-Mail-Adresse fehlt") from None


def mail_content(sender, recipient, subject, text, message_id, created_at, attachment=None):
    message = EmailMessage(policy=policy.SMTP)
    message["From"] = str(Address("Secret Webdesign", addr_spec=email_address(sender)))
    message["To"] = email_address(recipient)
    message["Reply-To"] = email_address(sender)
    message["Subject"] = subject
    message["Message-ID"] = message_id
    message["X-Website-Outbox-ID"] = message_id
    message["Date"] = format_datetime(created_at)
    message.set_content(text)
    paragraphs = []
    for part in text.split("\n\n"):
        html = re.sub(r"https://[^\s<]+", lambda match: '<a href="' + match[0] + '">' + match[0] + "</a>", escape(part))
        paragraphs.append("<p>" + html.replace("\n", "<br />") + "</p>")
    document = '<!doctype html><html lang="de"><head><meta charset="UTF-8" /><title>' + escape(subject) + "</title></head><body>"
    message.add_alternative(document + "".join(paragraphs) + "</body></html>", subtype="html")
    if attachment:
        message.add_attachment(attachment[1], maintype="application", subtype="pdf", filename=attachment[0])
    return message.as_bytes()


def outbox_marker(content):
    message = BytesParser(policy=policy.default).parsebytes(content)
    values = message.get_all("X-Website-Outbox-ID", [])
    if not values:
        return None
    value = str(values[0]).strip()
    if len(values) != 1 or len(value) > 180 or not re.fullmatch(r"<[A-Za-z0-9_.+=/-]+@[A-Za-z0-9.-]+>", value):
        raise MailContextUnavailable("Outbox-Kennung ist nicht eindeutig")
    return value


def mail_fingerprint(content):
    message = BytesParser(policy=policy.default).parsebytes(content)
    values = {}
    for name in ["From", "To", "Reply-To", "Subject", "Message-ID"]:
        headers = message.get_all(name, [])
        if len(headers) != 1:
            raise MailContextUnavailable("E-Mail-Kopfzeilen sind nicht eindeutig")
        values[name] = str(headers[0])
    marker = outbox_marker(content)
    if marker:
        values["X-Website-Outbox-ID"] = marker
        del values["Message-ID"]
    if message.get_all("Cc") or message.get_all("Bcc") or any(name.lower().startswith("resent-") for name in message):
        raise MailContextUnavailable("E-Mail enthält zusätzliche Empfänger")
    parts = []
    for part in message.walk():
        if part.is_multipart():
            continue
        data = part.get_payload(decode=True) or b""
        if part.get_content_maintype() == "text":
            data = data.replace(b"\r\n", b"\n")
        parts.append(
            [
                part.get_content_type(),
                part.get_content_charset(),
                part.get_content_disposition(),
                part.get_filename(),
                hashlib.sha256(data).hexdigest(),
            ]
        )
    values["parts"] = parts
    return hashlib.sha256(json.dumps(values, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
