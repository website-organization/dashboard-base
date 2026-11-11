from decimal import ROUND_HALF_UP, Decimal
from types import SimpleNamespace

from hypothesis import given, settings, strategies

from app.offer_pricing import offer_pricing
from app.test_cases.billing import profile
from app.unit_result import DetailedCase


class MoneyProperties(DetailedCase):
    @settings(max_examples=150, derandomize=True, database=None, deadline=None)
    @given(
        setup=strategies.integers(min_value=0, max_value=10000000),
        annual=strategies.integers(min_value=0, max_value=10000000),
        basis_points=strategies.integers(min_value=0, max_value=10000),
        included=strategies.booleans(),
    )
    def test_pricing_invariants(self, setup, annual, basis_points, included):
        with self.example(setup_cents=setup, annual_cents=annual, basis_points=basis_points, included=included):
            prices = SimpleNamespace(setup_amount=Decimal(setup) / 100, annual_amount=Decimal(annual) / 100)
            rate, cent = Decimal(basis_points) / 100, Decimal("0.01")
            billing = {**profile(), "tax_rate": str(rate), "tax_included": included, "tax_exemption": "Testbefreiung"}
            result = offer_pricing(prices, billing)
            net, tax, gross = (Decimal(result[key]) for key in ["net_amount", "tax_amount", "invoice_amount"])
            self.assertEqual(net + tax, gross)
            self.assertEqual(Decimal(result["setup_amount"]) + Decimal(result["annual_amount"]), gross)
            self.assertTrue(all(amount >= 0 and amount == amount.quantize(cent) for amount in [net, tax, gross]))
            if included:
                self.assertEqual(gross, prices.setup_amount + prices.annual_amount)
                self.assertEqual(net, (gross / (1 + rate / 100)).quantize(cent, rounding=ROUND_HALF_UP))
            else:
                self.assertEqual(net, prices.setup_amount + prices.annual_amount)
                self.assertEqual(Decimal(result["setup_amount"]), (prices.setup_amount * (1 + rate / 100)).quantize(cent, ROUND_HALF_UP))
            swapped = offer_pricing(SimpleNamespace(setup_amount=prices.annual_amount, annual_amount=prices.setup_amount), billing)
            self.assertEqual((net, tax, gross), tuple(Decimal(swapped[key]) for key in ["net_amount", "tax_amount", "invoice_amount"]))

    def test_rounding_at_half_cent(self):
        for amount, expected in [("0.49", "0.58"), ("0.50", "0.60"), ("0.51", "0.61")]:
            with self.subTest(amount=amount):
                result = offer_pricing(SimpleNamespace(setup_amount=Decimal(amount), annual_amount=Decimal("0.00")), profile())
                self.assertEqual(result["setup_amount"], expected)
                self.assertEqual(result["invoice_amount"], expected)

    def test_missing_tax_configuration(self):
        prices = SimpleNamespace(setup_amount=Decimal("1.00"), annual_amount=Decimal("0.00"))
        for change in [{"tax_rate": ""}, {"tax_included": None}, {"tax_included": 1}, {"tax_rate": "0", "tax_exemption": ""}]:
            with self.subTest(change=change):
                self.assertIsNone(offer_pricing(prices, {**profile(), **change}))
