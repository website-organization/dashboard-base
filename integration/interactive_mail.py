import hashlib
from email import policy
from email.parser import BytesParser
from unittest.mock import patch

from sqlalchemy import select

from app.database import database
from app.interactive_state import save_interactive_control
from app.invoice_creation import create_invoice
from app.mail_delivery import deliver_mail
from app.mail_errors import MailContextUnavailable
from app.models import CustomerOrder, Invoice, MailDelivery
from app.test_cases.customer_orders import buyer_profile
from integration.interactive_fixtures import InteractiveCase
from integration.order_fixtures import order_configuration


class InteractiveMailCases(InteractiveCase):
    def setUp(self):
        super().setUp()
        self.run = self.start_interactive()
        self.advance_interactive(self.run)
        self.advance_interactive(self.run)
        self.assertEqual(self.action(self.run, "continue").status_code, 200)
        self.advance_interactive(self.run)
        self.case = self.interactive_case(self.run)
        order_configuration()
        order = CustomerOrder(
            customer_id=self.case.customer_id,
            billing=buyer_profile(),
            terms_version="own-invoice-fixture-1",
            terms_text="Own confirmed invoice fixture",
            setup_amount=100,
            annual_amount=50,
            invoice_amount=150,
        )
        database.session.add(order)
        database.session.commit()
        create_invoice({"order_id": order.id})
        self.invoice = database.session.scalars(select(Invoice).where(Invoice.customer_id == self.case.customer_id)).one()
        self.payload = {"template": "INVOICE", "invoice_id": self.invoice.id}

    def test_actual_pdf_and_message_are_stored_in_sent_mail_without_constructing_gmail_client(self):
        self.assertTrue(self.invoice.document.startswith(b"%PDF-"))
        self.assertEqual(self.case.invoice_id, self.invoice.id)
        with patch("app.mail_delivery.GmailClient", side_effect=AssertionError("External Gmail must never be constructed")):
            for _ in range(3):
                deliver_mail(self.payload)
        rows = list(database.session.scalars(select(MailDelivery)))
        self.assertEqual(len(rows), 1)
        delivery = rows[0]
        self.assertEqual((delivery.template, delivery.status), ("INVOICE", "SENT"))
        self.assertEqual(delivery.content_sha256, hashlib.sha256(delivery.content).hexdigest())
        self.assertEqual(delivery.context["interactive_test"], {"run_id": self.run.id, "external_delivery": "SIMULATED"})
        message = BytesParser(policy=policy.default).parsebytes(delivery.content)
        attachments = list(message.iter_attachments())
        self.assertEqual(len(attachments), 1)
        self.assertEqual(attachments[0].get_payload(decode=True), self.invoice.document)
        catalog = self.admin_client.get("/api/mail-deliveries?status=SENT")
        self.assertEqual(catalog.status_code, 200)
        self.assertEqual([item["id"] for item in catalog.json["items"]], [delivery.id])
        detail = self.admin_client.get(f"/api/mail-deliveries/{delivery.id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json["attachments"][0]["filename"], self.invoice.reference + ".pdf")

    def test_terminal_test_cannot_send_preview_or_invoice_or_fall_back_to_real_gmail(self):
        save_interactive_control(self.run, status="CANCELLED")
        database.session.commit()
        with patch("app.mail_delivery.GmailClient", side_effect=AssertionError("External Gmail must never be constructed")):
            for payload in [self.payload, {"template": "PREVIEW", "customer_id": self.case.customer_id}]:
                with self.subTest(template=payload["template"]), self.assertRaises(MailContextUnavailable):
                    deliver_mail(payload)
                database.session.rollback()
        self.assertEqual(list(database.session.scalars(select(MailDelivery))), [])
