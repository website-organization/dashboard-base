from datetime import UTC, datetime
from email import policy
from email.parser import BytesParser

from app.mail_message import mail_content


def own_message(attachment=True):
    content = mail_content(
        "own-sender@example.invalid",
        "own-recipient@example.invalid",
        "Own subject äöü <safe>",
        'Own text <script>alert("own")</script>\n\nhttps://example.org/own?x=1&y=2',
        "<own-message@example.invalid>",
        datetime(2026, 1, 1, tzinfo=UTC),
        ("own.pdf", b"own exact PDF bytes") if attachment else None,
    )
    return BytesParser(policy=policy.default).parsebytes(content)


def wire(message):
    return message.as_bytes(policy=policy.SMTP)
