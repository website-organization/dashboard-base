import hashlib
from datetime import UTC, datetime
from email.message import EmailMessage

from app.database import database
from app.models import MailDelivery
from integration.inventory_fixtures import InventoryCase


class ActualCustomerDocumentCases(InventoryCase):
    def delivery(self, customer, template="INVOICE"):
        message = EmailMessage()
        message.set_content("Own isolated message")
        content = b"%PDF-1.4\nOwn immutable attachment\n%%EOF"
        message.add_attachment(content, maintype="application", subtype="pdf", filename="own-invoice.pdf")
        raw = message.as_bytes()
        delivery = MailDelivery(
            customer_id=customer.id,
            business_key="own-document-" + customer.id,
            template=template,
            sender="own@example.invalid",
            recipient="own@example.invalid",
            subject="Own document",
            message_id="own-document-" + customer.id,
            content=raw,
            content_sha256=hashlib.sha256(raw).hexdigest(),
            context={},
            status="SENT",
            sent_at=datetime.now(UTC),
        )
        database.session.add(delivery)
        database.session.commit()
        return delivery, content

    def test_actual_sent_pdf_download_binds_customer_delivery_part_and_original_bytes(self):
        customer = self.customer(1)
        other = self.customer(2)
        delivery, content = self.delivery(customer)
        documents = self.get("/api/admin/customers/" + customer.access_code)["documents"]
        self.assertEqual(len(documents), 1)
        document = documents[0]
        self.assertEqual((document["filename"], document["sha256"]), ("own-invoice.pdf", hashlib.sha256(content).hexdigest()))
        response = self.admin_client.get(document["url"])
        self.assertEqual((response.status_code, response.data), (200, content))
        self.assertTrue(response.headers["Content-Type"].startswith("application/pdf"))
        self.assertEqual(self.client.get(document["url"]).status_code, 401)
        self.assertEqual(self.freelancer_client.get(document["url"]).status_code, 403)
        foreign = document["url"].replace(customer.access_code, other.access_code)
        self.assertEqual(self.admin_client.get(foreign).status_code, 404)
        self.assertEqual(self.admin_client.get(document["url"].rsplit("/", 1)[0] + "/999").status_code, 404)
        self.assertEqual(database.session.get(MailDelivery, delivery.id).content_sha256, hashlib.sha256(delivery.content).hexdigest())

    def test_actual_unconfirmed_or_changed_message_never_exposes_pdf_as_sent_document(self):
        customer = self.customer(1)
        delivery, _ = self.delivery(customer, template="PREVIEW")
        document = self.get("/api/admin/customers/" + customer.access_code)["documents"][0]
        for field, value in [("status", "PREPARED"), ("sent_at", None), ("content", b"Own changed MIME"), ("content_sha256", "f" * 64)]:
            original = getattr(delivery, field)
            setattr(delivery, field, value)
            database.session.commit()
            with self.subTest(changed=field):
                self.assertEqual(self.get("/api/admin/customers/" + customer.access_code)["documents"], [])
                self.assertEqual(self.admin_client.get(document["url"]).status_code, 404)
            setattr(delivery, field, original)
            database.session.commit()
