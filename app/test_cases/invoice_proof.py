import hashlib
import unittest
from copy import deepcopy
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from app.payment_matching import invoice_problem


class InvoiceProofCases(unittest.TestCase):
    def test_invoice_amount_proof_accepts_exact_numbers_and_rejects_wrong_json_types_without_mutation(self):
        document = b"Own immutable invoice bytes"
        invoice = SimpleNamespace(
            customer_id="own-test",
            document=document,
            document_sha256=hashlib.sha256(document).hexdigest(),
            amount=Decimal("150.00"),
            reference="OWN-INVOICE",
            snapshot={},
        )
        order = SimpleNamespace(confirmed_at=True, invoice_amount=invoice.amount)
        with patch("app.payment_matching.database") as boundary:
            boundary.session.scalar.return_value = order
            for value, expected in [
                ("150.00", None),
                ("1.5e2", None),
                (" 150 ", None),
                (150, None),
                (150.0, None),
                (Decimal("150"), None),
                (None, "INVALID_DOCUMENT"),
                ([], "INVALID_DOCUMENT"),
                ({}, "INVALID_DOCUMENT"),
                ([0, [1, 5, 0], 0], "INVALID_DOCUMENT"),
                (True, "INVALID_DOCUMENT"),
                ("not-a-number", "INVALID_DOCUMENT"),
                ("149.99", "INVALID_DOCUMENT"),
                ("NaN", "INVALID_DOCUMENT"),
                ("sNaN", "INVALID_DOCUMENT"),
                ("Infinity", "INVALID_DOCUMENT"),
            ]:
                invoice.snapshot = {"reference": invoice.reference, "gross_amount": value}
                original = deepcopy(invoice.snapshot)
                with self.subTest(value=value):
                    self.assertEqual(invoice_problem(invoice), expected)
                    self.assertEqual(invoice.snapshot, original)
