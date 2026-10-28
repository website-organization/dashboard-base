import re
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser

from app.mail_errors import MailContextUnavailable
from app.mail_message import email_address


class MailContentRejected(ValueError):
    pass


class MailText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden, self.parts = [], []

    def handle_starttag(self, tag, attributes):
        if tag in {"script", "style", "head", "template"}:
            self.hidden.append(tag)
        if not self.hidden and tag in {"br", "div", "p", "li", "tr", "h1", "h2", "h3"}:
            self.parts.append("\n")
        if not self.hidden and tag in {"a", "img"}:
            address = dict(attributes).get("href" if tag == "a" else "src") or ""
            if address.startswith(("https://", "http://", "mailto:", "tel:", "cid:")) and len(address) <= 4096:
                self.parts.append(" " + address + " ")

    def handle_endtag(self, tag):
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
        if not self.hidden and tag in {"div", "p", "li", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def incoming_content(content, legacy=False):
    if len(content) > 8 * 1024 * 1024:
        raise MailContentRejected("MESSAGE_TOO_LARGE")
    try:
        message = BytesParser(policy=policy.default).parsebytes(content)
        if sum(1 for part in message.walk()) > 100:
            raise MailContentRejected("TOO_MANY_PARTS")
        automatic = str(message.get("Auto-Submitted", "no")).strip().lower() != "no"
        automatic = automatic or str(message.get("Precedence", "")).strip().lower() in {"bulk", "list", "junk"}
        if automatic or message.get_content_type() == "multipart/report":
            return None
        senders = message.get_all("From", [])
        if len(senders) != 1 or len(senders[0].addresses) != 1 or len(message.get_all("Subject", [])) > 1:
            raise MailContentRejected("INVALID_HEADERS")
        sender = email_address(senders[0].addresses[0].addr_spec)
        subject = str(message.get("Subject", ""))
        part = message.get_body(preferencelist=("plain", "html"))
        if part is None or len(subject) > 1000:
            raise MailContentRejected("INVALID_CONTENT")
        body = part.get_content()
        if not isinstance(body, str) or len(body) > 500000:
            raise MailContentRejected("MESSAGE_TOO_LARGE")
        if part.get_content_type() == "text/html":
            parser = MailText()
            parser.feed(body)
            body = "".join(parser.parts)
        text = subject + "\n\n" + body
        if not text.strip() or len(text) > 100000 or any(ord(character) < 32 and character not in "\r\n\t" for character in text):
            raise MailContentRejected("INVALID_CONTENT")
        identifier = r"(?:[A-Za-z0-9_-]{8}|[A-Za-z0-9_-]{10})" if legacy else r"[A-Za-z0-9_-]{10}"
        pattern = r"(?<![A-Za-z0-9_-])" + identifier + r"(?![A-Za-z0-9_-])"
        candidates = set(re.findall(pattern, text))
        if len(candidates) > 4096:
            raise MailContentRejected("TOO_MANY_IDENTIFIERS")
        return sender, text, candidates
    except MailContentRejected:
        raise
    except (ValueError, TypeError, LookupError, AttributeError, MailContextUnavailable):
        raise MailContentRejected("INVALID_CONTENT") from None
