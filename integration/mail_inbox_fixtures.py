import base64
from datetime import UTC, datetime
from email import policy
from email.message import EmailMessage
from unittest.mock import Mock, patch

from app.database import database
from app.models import Mailbox
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class ControlledInboxCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.customer = approved_customer(1)
        self.account = "own-mailbox@example.invalid"
        self.mailbox = Mailbox(account=self.account, history_id="1", activated_at=datetime(2026, 1, 1, tzinfo=UTC))
        database.session.add(self.mailbox)
        database.session.commit()
        self.provider = Mock(email=self.account)
        for module in ["app.mail_receive", "app.mail_sync"]:
            boundary = patch(module + ".GmailClient", return_value=self.provider)
            boundary.start()
            self.addCleanup(boundary.stop)
        self.assertIsNone(self.application.config["GMAIL_CREDENTIALS_FILE"])
        message = EmailMessage(policy=policy.SMTP)
        message["From"] = "own@example.invalid"
        message["To"] = self.account
        message["Subject"] = "Own change request " + self.customer.access_code
        message.set_content("Please change my own website, customer " + self.customer.access_code)
        self.raw = message.as_bytes()

    def incoming(self, identifier="own-message-1", **changes):
        return {
            "id": identifier,
            "labelIds": ["INBOX"],
            "internalDate": "1767225660000",
            "raw": base64.urlsafe_b64encode(self.raw).decode(),
            **changes,
        }
