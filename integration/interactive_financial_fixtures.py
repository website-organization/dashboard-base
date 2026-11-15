import hashlib
from decimal import Decimal

from sqlalchemy import select

from app.database import database
from app.mock_run_payment import pay_mock_invoice
from app.models import CustomerOrder, Invoice, Job
from integration.interactive_browser_fixtures import InteractiveBrowserCase


class InteractiveFinancialCase(InteractiveBrowserCase):
    def setUp(self):
        super().setUp()
        amount = Decimal("150.00")
        document = b"Own immutable integration invoice document"
        self.invoice = Invoice(
            customer_id=self.customer.id,
            reference="SW-2026-0990090",
            amount=amount,
            document=document,
            document_sha256=hashlib.sha256(document).hexdigest(),
            snapshot={"reference": "SW-2026-0990090", "gross_amount": str(amount)},
        )
        order = CustomerOrder(customer_id=self.customer.id, billing={}, terms_version="own-1", terms_text="Own integration terms")
        database.session.add_all([self.invoice, order])
        database.session.flush()
        self.case.invoice_id = self.invoice.id
        for job in database.session.scalars(select(Job).where(Job.kind == "BUILD")):
            job.status = "DONE"
        database.session.commit()
        self.payment_id = pay_mock_invoice(self.case.id)

    def payment_page(self, **query):
        response = self.admin_client.get("/api/payments", query_string=query)
        self.assertEqual(response.status_code, 200, response.json)
        return response.json
