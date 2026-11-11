from email import policy
from email.parser import BytesParser
from unittest.mock import patch

from app.database import database
from app.invoice_creation import create_invoice
from app.mail_context import mail_identity
from app.mail_delivery import deliver_mail
from app.mail_errors import MailContextUnavailable
from app.models import CustomerOrder, Invoice, MailDelivery, Target
from integration.mail_provider import ControlledGmailProvider
from integration.order_fixtures import order_fixture, submit_order
from integration.support import IntegrationCase


class ActualInvoiceMailContextCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = order_fixture(self)
        self.assertEqual(submit_order(self, self.selected).status_code, 303)
        self.order = database.session.query(CustomerOrder).one()
        create_invoice({"order_id": self.order.id})
        self.invoice = database.session.query(Invoice).one()
        self.payload = {"template": "INVOICE", "invoice_id": self.invoice.id}
        self.provider = ControlledGmailProvider()
        boundary = patch("app.mail_delivery.GmailClient", return_value=self.provider)
        boundary.start()
        self.addCleanup(boundary.stop)
        self.assertIsNone(self.application.config["GMAIL_CREDENTIALS_FILE"])

    def test_invoice_delivery_uses_confirmed_buyer_and_original_exact_pdf_not_current_lead_email(self):
        target = database.session.get(Target, self.selected.preview.customer.target_id)
        target.email = "own-later-lead@example.invalid"
        database.session.commit()
        deliver_mail(self.payload)
        delivery = database.session.query(MailDelivery).one()
        self.assertEqual((delivery.template, delivery.status, delivery.recipient), ("INVOICE", "SENT", self.order.billing["email"]))
        self.assertEqual(delivery.context["document_sha256"], self.invoice.document_sha256)
        message = BytesParser(policy=policy.default).parsebytes(next(iter(self.provider.sent_rows.values())))
        self.assertEqual(str(message["To"]), self.order.billing["email"])
        attachment = list(message.iter_attachments())
        self.assertEqual(len(attachment), 1)
        self.assertEqual(attachment[0].get_filename(), self.invoice.reference + ".pdf")
        self.assertEqual(attachment[0].get_payload(decode=True), self.invoice.document)
        deliver_mail(self.payload)
        self.assertEqual(len(self.provider.sent_attempts), 1)

    def test_changed_order_buyer_cannot_redirect_existing_invoice(self):
        self.order.billing = {**self.order.billing, "email": "own-changed-buyer@example.invalid"}
        database.session.commit()
        with self.assertRaises(MailContextUnavailable):
            deliver_mail(self.payload)
        self.assertEqual(database.session.query(MailDelivery).count(), 0)
        self.assertEqual(self.provider.created, [])
        self.assertEqual(self.provider.sent_attempts, [])

    def test_corrupt_invoice_cannot_create_or_send_a_draft(self):
        self.invoice.document += b"Own untrusted bytes"
        database.session.commit()
        with self.assertRaises(MailContextUnavailable):
            deliver_mail(self.payload)
        self.assertEqual(database.session.query(MailDelivery).count(), 0)
        self.assertEqual(self.provider.created, [])
        self.assertEqual(self.provider.sent_attempts, [])

    def test_invalid_mail_payload_and_missing_identity_are_rejected_before_delivery(self):
        for value in [
            None,
            [],
            {},
            {"template": "OTHER"},
            {"template": "INVOICE", "invoice_id": True},
            {"template": "INVOICE", "invoice_id": "1"},
            {"template": "INVOICE", "invoice_id": 2147483647},
            {"template": "PREVIEW", "customer_id": "missing-own"},
            {**self.payload, "extra": True},
        ]:
            with self.subTest(payload=value), self.assertRaises(MailContextUnavailable):
                mail_identity(value)
        self.assertEqual(database.session.query(MailDelivery).count(), 0)
        self.assertEqual(self.provider.created, [])
