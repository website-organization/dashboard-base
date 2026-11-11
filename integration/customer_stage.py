from copy import deepcopy

from app.database import database
from app.payment_reconciliation import match_payments
from integration.inventory_fixtures import InventoryCase
from integration.payment_fixtures import booked_transaction, confirmed_invoice


class ActualCustomerStageCases(InventoryCase):
    def test_actual_paid_customer_category_uses_same_immutable_invoice_proof_as_domain_access(self):
        customer, _, invoice = confirmed_invoice()
        booked_transaction(1)
        match_payments({})
        original = deepcopy(invoice.snapshot)
        row = self.get("/api/admin/customers/" + customer.access_code)
        self.assertEqual(row["category"], "PAID_DNS_PENDING")
        for snapshot in [
            {**original, "gross_amount": "149.99"},
            {key: value for key, value in original.items() if key != "gross_amount"},
            {**original, "gross_amount": None},
            {**original, "gross_amount": []},
            {**original, "gross_amount": "not-a-number"},
        ]:
            invoice.snapshot = snapshot
            database.session.commit()
            with self.subTest(snapshot=snapshot):
                self.assertEqual(self.get("/api/admin/customers/" + customer.access_code)["category"], "INVOICE_REQUESTED")
        invoice.snapshot = original
        database.session.commit()
        self.assertEqual(self.get("/api/admin/customers/" + customer.access_code)["category"], "PAID_DNS_PENDING")
        for amount in ["150", "1.5e2", 150, 150.0]:
            invoice.snapshot = {**original, "gross_amount": amount}
            database.session.commit()
            with self.subTest(valid_amount=amount):
                self.assertEqual(self.get("/api/admin/customers/" + customer.access_code)["category"], "PAID_DNS_PENDING")
