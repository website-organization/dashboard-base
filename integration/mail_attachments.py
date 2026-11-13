import hashlib
from email import policy
from email.parser import BytesParser

from sqlalchemy import select

from app.database import database
from app.invoice_creation import create_invoice
from app.mail_prepare import prepare_delivery
from app.models import CustomerOrder, Invoice, User
from integration.mail_provider import ControlledGmailProvider
from integration.order_fixtures import order_fixture, submit_order
from integration.support import IntegrationCase


class ActualMailAttachmentTests(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = order_fixture(self)
        self.assertEqual(submit_order(self, self.selected).status_code, 303)
        order = database.session.scalar(select(CustomerOrder))
        create_invoice({"order_id": order.id})
        invoice = database.session.scalar(select(Invoice))
        self.delivery = prepare_delivery(
            {"template": "INVOICE", "invoice_id": invoice.id}, "invoice:" + str(invoice.id), self.selected.preview.customer, ControlledGmailProvider()
        )
        self.admin = self.selected.preview.admin_client
        self.route = f"/api/mail-deliveries/{self.delivery.id}"

    def test_prepared_invoice_pdf_is_inline_and_unchanged(self):
        detail = self.admin.get(self.route)
        self.assertEqual(detail.status_code, 200)
        pdf = next(part for part in detail.json["attachments"] if part["content_type"] == "application/pdf")
        response = self.admin.get(pdf["url"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/pdf")
        self.assertTrue(response.headers["Content-Disposition"].startswith("inline;"))
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        original = next(
            part
            for part in BytesParser(policy=policy.default).parsebytes(self.delivery.content).walk()
            if part.get_content_type() == "application/pdf"
        )
        self.assertEqual(response.data, original.get_payload(decode=True))
        self.assertTrue(response.data.startswith(b"%PDF-"))
        self.assertEqual(len(response.data), pdf["size"])

    def test_pdf_is_admin_only_and_rejects_missing_part_and_tampered_message(self):
        detail = self.admin.get(self.route).json
        url = next(part["url"] for part in detail["attachments"] if part["url"])
        self.assertEqual(self.application.test_client().get(url).status_code, 401)
        self.assertEqual(self.client.get(url).status_code, 401)
        freelancer = database.session.scalar(select(User).where(User.role == "FREELANCER"))
        client = self.application.test_client()
        with client.session_transaction() as session:
            session["user_id"] = freelancer.id
        self.assertEqual(client.get(url).status_code, 403)
        self.assertEqual(self.admin.get(self.route + "/attachments/999999").status_code, 404)
        self.assertEqual(self.admin.get("/api/mail-deliveries/99999999999999/attachments/0").status_code, 404)
        self.delivery.content += b"tampered"
        database.session.commit()
        self.assertEqual(self.admin.get(url).status_code, 503)

    def test_non_pdf_attachment_is_never_served_as_html_or_trusted_by_filename(self):
        message = BytesParser(policy=policy.default).parsebytes(self.delivery.content)
        message.add_attachment("<h1>Not a PDF</h1>", subtype="html", filename="fake.pdf")
        self.delivery.content = message.as_bytes(policy=policy.SMTP)
        self.delivery.content_sha256 = hashlib.sha256(self.delivery.content).hexdigest()
        database.session.commit()
        detail = self.admin.get(self.route).json
        fake = next(part for part in detail["attachments"] if part["filename"] == "fake.pdf")
        self.assertIsNone(fake["url"])
        index = next(index for index, part in enumerate(message.walk()) if part.get_filename() == "fake.pdf")
        self.assertEqual(self.admin.get(self.route + "/attachments/" + str(index)).status_code, 404)
