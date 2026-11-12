import unittest
from decimal import Decimal
from types import SimpleNamespace

from werkzeug.exceptions import BadRequest

from app.billing_settings_validation import billing_limits, validate_profile
from app.offer_pricing import offer_pricing


def profile():
    return {
        **dict.fromkeys(billing_limits, ""),
        "version": 1,
        "company_name": "Testbetrieb",
        "street_name": "Teststraße",
        "house_number": "1",
        "postal_code": "00000",
        "city": "Testort",
        "country_code": "DE",
        "country_name": "Deutschland",
        "email": "test@example.invalid",
        "tax_rate": "19",
        "tax_included": False,
    }


class BillingCases(unittest.TestCase):
    def test_tax_exclusive(self):
        settings = SimpleNamespace(setup_amount=Decimal("100.00"), annual_amount=Decimal("50.00"))
        result = offer_pricing(settings, profile())
        self.assertEqual((result["setup_amount"], result["annual_amount"]), ("119.00", "59.50"))
        self.assertEqual((result["net_amount"], result["tax_amount"], result["invoice_amount"]), ("150.00", "28.50", "178.50"))

    def test_tax_inclusive(self):
        settings = SimpleNamespace(setup_amount=Decimal("119.00"), annual_amount=Decimal("59.50"))
        result = offer_pricing(settings, {**profile(), "tax_included": True})
        self.assertEqual((result["setup_amount"], result["annual_amount"]), ("119.00", "59.50"))
        self.assertEqual((result["net_amount"], result["tax_amount"], result["invoice_amount"]), ("150.00", "28.50", "178.50"))

    def test_tax_exemption(self):
        settings = SimpleNamespace(setup_amount=Decimal("100.00"), annual_amount=Decimal("50.00"))
        result = offer_pricing(settings, {**profile(), "tax_rate": "0", "tax_exemption": "Testbefreiung"})
        self.assertEqual((result["net_amount"], result["tax_amount"], result["invoice_amount"]), ("150.00", "0.00", "150.00"))

    def test_missing_tax_exemption(self):
        settings = SimpleNamespace(setup_amount=Decimal("100.00"), annual_amount=Decimal("50.00"))
        self.assertIsNone(offer_pricing(settings, {**profile(), "tax_rate": "0"}))

    def test_billing_control_characters(self):
        for field, value in [("company_name", "Test\nZeile"), ("email", "Test\r\nBcc: test@example.invalid")]:
            with self.subTest(field=field), self.assertRaises(BadRequest):
                validate_profile({**profile(), field: value})

    def test_tax_rate_limits(self):
        self.assertEqual(validate_profile(profile())["tax_rate"], "19.00")
        for rate in ["NaN", "Infinity", "-1", "100.01", "19.001", "abc"]:
            with self.subTest(rate=rate), self.assertRaises(BadRequest):
                validate_profile({**profile(), "tax_rate": rate})
