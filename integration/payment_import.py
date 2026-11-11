from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.bank_errors import BankConfigurationError, BankSnapshotConflict
from app.bank_store import bank_account, record_snapshot
from app.database import database
from app.models import BankTransaction, Invoice, Job, Payment
from app.payment_lock import PaymentDataError
from app.payment_matching import imported_payment, matching_invoice, verified_transaction
from integration.payment_fixtures import booked_transaction, confirmed_invoice, statement_row
from integration.support import IntegrationCase


class ActualPaymentImportCases(IntegrationCase):
    def test_snapshot_preserves_duplicate_occurrences_and_repeated_import(self):
        configuration = {"iban": "OWN-INTEGRATION-ACCOUNT", "first_date": date(2026, 1, 1)}
        bank_account(configuration)
        row = statement_row()
        self.assertEqual(record_snapshot(configuration, [row, row], date(2026, 1, 1), date(2026, 1, 3)), 2)
        original = [
            (entry.id, entry.amount, entry.details) for entry in database.session.scalars(select(BankTransaction).order_by(BankTransaction.id))
        ]
        self.assertEqual(len(original), 2)
        self.assertEqual({entry.occurrence for entry in database.session.scalars(select(BankTransaction))}, {1, 2})
        self.assertEqual(record_snapshot(configuration, [row, row], date(2026, 1, 1), date(2026, 1, 3)), 0)
        self.assertEqual(database.session.query(Job).count(), 1)
        with self.assertRaises(BankSnapshotConflict):
            record_snapshot(configuration, [row], date(2026, 1, 1), date(2026, 1, 3))
        database.session.rollback()
        self.assertEqual(
            [(entry.id, entry.amount, entry.details) for entry in database.session.scalars(select(BankTransaction).order_by(BankTransaction.id))],
            original,
        )
        with self.assertRaises(BankConfigurationError):
            bank_account({**configuration, "first_date": date(2026, 1, 2)})

    def test_imported_payment_is_unique_and_detects_changed_source_values(self):
        transaction = booked_transaction(1)
        payment = imported_payment(transaction)
        database.session.commit()
        identifier = payment.id
        self.assertEqual(imported_payment(transaction).id, identifier)
        self.assertEqual(database.session.query(Payment).count(), 1)
        original = (transaction.amount, transaction.currency, transaction.reference)
        for attribute, value in [("amount", Decimal("149.99")), ("currency", "USD"), ("reference", "changed")]:
            with self.subTest(attribute=attribute):
                setattr(payment, attribute, value)
                with database.session.no_autoflush, self.assertRaises(PaymentDataError):
                    verified_transaction(payment)
                with database.session.no_autoflush, self.assertRaises(PaymentDataError):
                    imported_payment(transaction)
                database.session.rollback()
        self.assertEqual((transaction.amount, transaction.currency, transaction.reference), original)
        self.assertEqual(database.session.query(Payment).count(), 1)

    def test_reference_uses_real_order_and_immutable_invoice(self):
        _, order, invoice = confirmed_invoice()
        transaction = booked_transaction(1)
        payment = imported_payment(transaction)
        database.session.commit()
        self.assertEqual(matching_invoice(payment, transaction), (invoice.id, None))
        payment.reference = "payment " + invoice.reference.lower()
        self.assertEqual(matching_invoice(payment, transaction), (invoice.id, None))
        for attribute, value, reason in [
            ("document", b"changed", "INVALID_DOCUMENT"),
            ("document", None, "NO_DOCUMENT"),
            ("snapshot", {"reference": invoice.reference, "gross_amount": "149.99"}, "INVALID_DOCUMENT"),
        ]:
            with self.subTest(attribute=attribute, reason=reason):
                original = getattr(invoice, attribute)
                setattr(invoice, attribute, value)
                self.assertEqual(matching_invoice(payment, transaction), (None, reason))
                setattr(invoice, attribute, original)
        order.invoice_amount = Decimal("149.99")
        self.assertEqual(matching_invoice(payment, transaction), (None, "INVALID_ORDER"))
        order.invoice_amount = invoice.amount
        invoice.created_at = invoice.created_at.replace(day=3)
        self.assertEqual(matching_invoice(payment, transaction), (None, "BEFORE_INVOICE"))
        invoice.created_at = invoice.created_at.replace(day=1)
        transaction.account = "MOCK-ACCEPTANCE-LEDGER"
        with database.session.no_autoflush:
            self.assertEqual(matching_invoice(payment, transaction), (None, "MOCK_PAYMENT_BOUNDARY"))
        database.session.rollback()
        self.assertEqual(database.session.get(Invoice, invoice.id).document, b"own immutable invoice bytes")
