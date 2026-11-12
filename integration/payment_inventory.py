from decimal import Decimal

from sqlalchemy import select

from app.database import database
from app.models import Job, Payment
from app.payment_inventory import payment_inventory_query, referenced_invoice
from integration.inventory_fixtures import InventoryCase
from integration.payment_fixtures import booked_transaction, confirmed_invoice


class ActualPaymentInventoryCases(InventoryCase):
    def payment(self, index, reference, invoice=None, status="UNMATCHED"):
        transaction = booked_transaction(index, "-10.00" if status == "REFUND" else "150.00", reference)
        payment = Payment(
            bank_transaction_id=transaction.id,
            reference=reference,
            amount=transaction.amount,
            currency="EUR",
            invoice_id=invoice.id if invoice else None,
            status=status,
        )
        database.session.add(payment)
        database.session.commit()
        return payment

    def test_actual_sql_requires_unique_known_standalone_reference_and_consistent_assignment(self):
        customer, _, invoice = confirmed_invoice()
        _, _, other = confirmed_invoice(2)
        expected = []
        rows = [
            (invoice.reference, invoice, "MATCHED", True),
            (invoice.reference.lower(), None, "UNMATCHED", True),
            (invoice.reference + " / " + invoice.reference, invoice, "MATCHED", True),
            (invoice.reference, invoice, "REFUND", True),
            ("SW-2026-9999999", None, "UNMATCHED", False),
            (invoice.reference + " / " + other.reference, None, "UNMATCHED", False),
            ("X" + invoice.reference, None, "UNMATCHED", False),
            (invoice.reference + "-X", None, "UNMATCHED", False),
            (invoice.reference, other, "MATCHED", False),
            ("No invoice reference", None, "UNMATCHED", False),
        ]
        for index, (reference, assigned, status, included) in enumerate(rows, 1):
            with self.subTest(reference_class=index):
                payment = self.payment(index, reference, assigned, status)
                self.assertEqual(referenced_invoice(payment), invoice if included else None)
                if included:
                    expected.append(payment.id)
        snapshot = [(row.id, row.version, row.invoice_id, row.reference) for row in database.session.scalars(select(Payment).order_by(Payment.id))]
        self.assertEqual(sorted(database.session.scalars(payment_inventory_query().with_only_columns(Payment.id))), expected)
        result = self.get("/api/payments")
        self.assertEqual((result["total"], [row["id"] for row in result["items"]]), (4, list(reversed(expected))))
        self.assertTrue(all(row["customer_id"] == customer.access_code for row in result["items"]))
        self.assertTrue(all(row["invoice_delivery_id"] is None for row in result["items"]))
        self.assertEqual(
            snapshot, [(row.id, row.version, row.invoice_id, row.reference) for row in database.session.scalars(select(Payment).order_by(Payment.id))]
        )
        self.assertEqual(database.session.query(Job).count(), 0)

    def test_actual_api_filters_pages_and_role_guards_preserve_payment_state(self):
        _, _, invoice = confirmed_invoice()
        _, _, overpaid = confirmed_invoice(2)
        invoice.received_amount = Decimal("150.00")
        overpaid.received_amount = Decimal("151.00")
        payments = [
            self.payment(index, invoice.reference, invoice if status in {"MATCHED", "REFUND"} else None, status)
            for index, status in enumerate(["MATCHED", "UNMATCHED", "REFUND", "IGNORED"], 1)
        ]
        payments.append(self.payment(5, overpaid.reference, overpaid, "MATCHED"))
        pages = [self.get("/api/payments", page=page, page_size=2) for page in [1, 2, 3]]
        self.assertEqual([(page["total"], len(page["items"])) for page in pages], [(5, 2), (5, 2), (5, 1)])
        self.assertEqual([row["id"] for page in pages for row in page["items"]], [row.id for row in reversed(payments)])
        for needed, indexes in [("true", [4, 2, 1]), ("false", [3, 0])]:
            with self.subTest(needs_review=needed):
                self.assertEqual([row["id"] for row in self.get("/api/payments", needs_review=needed)["items"]], [payments[i].id for i in indexes])
        for status, indexes in [("MATCHED", [4, 0]), ("UNMATCHED", [1]), ("REFUND", [2]), ("IGNORED", [3])]:
            with self.subTest(status=status):
                self.assertEqual([row["id"] for row in self.get("/api/payments", status=status)["items"]], [payments[i].id for i in indexes])
        for query in [{"status": "unknown"}, {"needs_review": "yes"}, {"page": 0}, {"page": "x"}, {"page_size": 0}, {"page_size": 101}]:
            with self.subTest(query=query):
                self.assertEqual(self.admin_client.get("/api/payments", query_string=query).status_code, 400)
        self.assertEqual(self.client.get("/api/payments").status_code, 401)
        self.assertEqual(self.freelancer_client.get("/api/payments").status_code, 403)
        self.assertEqual(self.get("/api/payments", page=4, page_size=2), {"items": [], "total": 5})
        self.assertEqual(self.get("/api/payments", page_size=100)["total"], 5)
        self.assertEqual(
            [(row.status, row.version) for row in database.session.scalars(select(Payment).order_by(Payment.id))],
            [("MATCHED", 1), ("UNMATCHED", 1), ("REFUND", 1), ("IGNORED", 1), ("MATCHED", 1)],
        )
        payments[2].reverses_id = payments[0].id
        database.session.commit()
        self.assertEqual([row["id"] for row in self.get("/api/payments", needs_review="true")["items"]], [payments[4].id, payments[1].id])
        self.assertEqual(database.session.query(Job).count(), 0)
