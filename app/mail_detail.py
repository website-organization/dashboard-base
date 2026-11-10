import hashlib
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser

from flask import abort

from app.mail_inventory import mail_record


class MessageText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.fragments = []
        self.ignored = 0

    def handle_starttag(self, tag, attributes):
        if tag in {"script", "style"}:
            self.ignored += 1
        elif not self.ignored and tag in {"p", "div", "br", "li", "tr", "h1", "h2", "h3"}:
            self.fragments.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.ignored = max(0, self.ignored - 1)

    def handle_data(self, data):
        if not self.ignored:
            self.fragments.append(data)


def decoded_body(part):
    content = part.get_payload(decode=True) or b""
    try:
        return content.decode(part.get_content_charset() or "utf-8", errors="replace")
    except LookupError:
        return content.decode("utf-8", errors="replace")


def mail_detail(delivery):
    if not delivery.content or hashlib.sha256(delivery.content).hexdigest() != delivery.content_sha256:
        abort(503, "Der gespeicherte Nachrichteninhalt ist nicht unverändert verfügbar.")
    message = BytesParser(policy=policy.default).parsebytes(delivery.content)
    body = message.get_body(preferencelist=("plain", "html"))
    content = decoded_body(body) if body else ""
    if body and body.get_content_type() == "text/html":
        parser = MessageText()
        parser.feed(content)
        content = "".join(parser.fragments).strip()
    attachments = [
        {"filename": part.get_filename() or "Anhang", "content_type": part.get_content_type(), "size": len(part.get_payload(decode=True) or b"")}
        for part in message.iter_attachments()
    ]
    return {"delivery": mail_record(delivery), "sender": delivery.sender, "subject": delivery.subject, "text": content, "attachments": attachments}
