import unittest
from copy import deepcopy
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.payment_balance import refund_links
from app.payment_matching import assign_payment, matching_invoice, payment_status


def payment(identifier=1, amount="10.00", **changes):
    return SimpleNamespace(
        **{
            "id": identifier,
            "amount": Decimal(amount),
            "currency": "EUR",
            "reference": "own-reference",
            "bank_transaction_id": "own-transaction",
            "invoice_id": None,
            "assignment_source": "NONE",
            "review_reason": None,
            "status": "UNMATCHED",
            "reverses_id": None,
            "version": 1,
            **changes,
        }
    )


def transaction(counterparty="own-A", day=1):
    return SimpleNamespace(details={"remoteIban": [counterparty]} if counterparty else {}, booking_date=date(2026, 1, day))


class PaymentRuleCases(unittest.TestCase):
    def test_payment_status_combinations(self):
        for invoice, source, amount, expected in [
            (None, "NONE", "10.00", "UNMATCHED"),
            (None, "MANUAL", "10.00", "IGNORED"),
            (1, "MANUAL", "10.00", "MATCHED"),
            (1, "AUTOMATIC", "-10.00", "REFUND"),
            (None, "NONE", "-10.00", "UNMATCHED"),
        ]:
            with self.subTest(invoice=invoice, source=source, amount=amount):
                self.assertEqual(payment_status(payment(amount=amount, invoice_id=invoice, assignment_source=source)), expected)

    def test_assignment_idempotency_and_immutable_bank_values(self):
        row = payment(reverses_id=2)
        immutable = {key: getattr(row, key) for key in ["amount", "currency", "reference", "bank_transaction_id"]}
        self.assertTrue(assign_payment(row, 3, "MANUAL", "own-reason"))
        self.assertEqual((row.invoice_id, row.status, row.reverses_id, row.version), (3, "MATCHED", None, 2))
        self.assertFalse(assign_payment(row, 3, "MANUAL", "own-reason"))
        self.assertEqual(row.version, 2)
        self.assertEqual({key: getattr(row, key) for key in immutable}, immutable)
        self.assertTrue(assign_payment(row, None, "MANUAL", "own-ignore"))
        self.assertEqual((row.status, row.version), ("IGNORED", 3))

    def test_matching_rejects_ambiguous_missing_and_foreign_currency_before_lookup(self):
        for changes, reason in [
            ({"currency": "USD"}, "WRONG_CURRENCY"),
            ({"amount": Decimal("0.00")}, "ZERO_AMOUNT"),
            ({"reference": "no invoice"}, "NO_REFERENCE"),
            ({"reference": "SW-2026-123456"}, "NO_REFERENCE"),
            ({"reference": "XSW-2026-1234567"}, "NO_REFERENCE"),
            ({"reference": "SW-2026-1234567-X"}, "NO_REFERENCE"),
            ({"reference": "SW-2026-1234567 SW-2026-7654321"}, "AMBIGUOUS_REFERENCE"),
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(matching_invoice(payment(**changes), None), (None, reason))

    def test_refund_link_requires_amount_counterparty_and_order(self):
        for refund_amount, party, day, expected in [
            ("-10.00", "own-A", 2, 1),
            ("-9.99", "own-A", 2, None),
            ("-10.00", "own-B", 2, None),
            ("-10.00", None, 2, None),
            ("-10.00", "own-A", 1, None),
        ]:
            with self.subTest(amount=refund_amount, party=party, day=day):
                paid, refunded = payment(), payment(2, refund_amount)
                transactions = {1: transaction(day=2), 2: transaction(party, day)}
                original = deepcopy(transactions)
                refund_links([paid, refunded], transactions)
                self.assertEqual(refunded.reverses_id, expected)
                self.assertEqual(transactions[1].details, original[1].details)
                self.assertEqual(transactions[2].booking_date, original[2].booking_date)

    def test_refund_ambiguity_explicit_choice_and_no_double_use(self):
        payments = [payment(1), payment(2), payment(3, "-10.00")]
        transactions = {1: transaction(), 2: transaction(), 3: transaction(day=2)}
        refund_links(payments, transactions)
        self.assertIsNone(payments[2].reverses_id)
        payments[2].reverses_id = 1
        refund_links(payments, transactions)
        self.assertEqual(payments[2].reverses_id, 1)
        second_refund = payment(4, "-10.00")
        transactions[4] = transaction(day=3)
        refund_links([payments[0], payments[2], second_refund], transactions)
        self.assertEqual(payments[2].reverses_id, 1)
        self.assertIsNone(second_refund.reverses_id)
        previous = payments[2].version
        refund_links([payments[0], payments[2]], transactions)
        self.assertEqual(payments[2].version, previous)
