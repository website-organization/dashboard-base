from datetime import date
from decimal import Decimal

from defusedxml.ElementTree import fromstring
from hypothesis import given, settings, strategies

from app.bank_errors import BankDataError
from app.bank_identity import statement_signature
from app.bank_statements import bank_amount, bank_date, single, variables, verify_account
from app.unit_result import DetailedCase


class BankValueCases(DetailedCase):
    def test_exact_amounts_and_currencies(self):
        examples = {"0:EUR": ("0.00", "EUR"), "-1/2:EUR": ("-0.50", "EUR"), "+123.45:USD": ("123.45", "USD")}
        examples["9999999999999999.99:EUR"] = ("9999999999999999.99", "EUR")
        for value, expected in examples.items():
            with self.subTest(value=value):
                self.assertEqual(bank_amount(value), expected)

    def test_ambiguous_or_overflow_amounts(self):
        for value in ["", "1/0:EUR", "1/3:EUR", "0.001:EUR", "NaN:EUR", "1:eur", "1,00:EUR", " 1:EUR", "1:EUR\n", "1e3:EUR"]:
            with self.subTest(value=value), self.assertRaises(BankDataError):
                bank_amount(value)
        for value in ["10000000000000000:EUR", "-10000000000000000:EUR", "1" * 101 + ":EUR"]:
            with self.subTest(value=value), self.assertRaises(BankDataError):
                bank_amount(value)

    @settings(max_examples=150, derandomize=True, database=None, deadline=None)
    @given(cents=strategies.integers(min_value=-(10**18 - 1), max_value=10**18 - 1))
    def test_fractional_cent_round_trip(self, cents):
        with self.example(cents=cents):
            value, currency = bank_amount(f"{cents}/100:EUR")
            self.assertEqual(currency, "EUR")
            self.assertEqual(bank_amount(value + ":EUR"), (value, currency))
            self.assertEqual(Decimal(value) * 100, cents)

    def test_calendar_boundaries(self):
        for value in ["20240229", "20260101", "20261231"]:
            with self.subTest(value=value):
                self.assertEqual(bank_date(value), date(int(value[:4]), int(value[4:6]), int(value[6:])).isoformat())
        for value in ["20260229", "20260001", "20261301", "00000101", "2026011", "2026-01-01", "20260101\n"]:
            with self.subTest(value=value), self.assertRaises(BankDataError):
                bank_date(value)

    def test_unique_xml_variables(self):
        node = fromstring('<x><purpose type="var"><value>a</value><value>b</value></purpose><ignored type="group" /></x>')
        self.assertEqual(variables(node), {"purpose": ["a", "b"]})
        self.assertEqual(single({}, "absent"), "")
        self.assertEqual(single({"field": ["a"]}, "FIELD"), "a")
        for content in [
            '<x><a type="var"/><a type="var"/></x>',
            '<x><a type="var"><wrong/></a></x>',
            '<x><a type="var"><value><nested/></value></a></x>',
        ]:
            with self.subTest(content=content), self.assertRaises(BankDataError):
                variables(fromstring(content))
        with self.assertRaises(BankDataError):
            single({"field": ["a", "b"]}, "field")

    def test_account_binding(self):
        iban = "DE89370400440532013000"
        for fields in [{"iban": [iban]}, {"bankcode": [iban[4:12]], "accountnumber": [iban[12:]]}]:
            with self.subTest(fields=fields):
                self.assertIsNone(verify_account(fields, iban, parent=True))
        for fields in [{}, {"iban": ["DE00370400440532013000"]}, {"bankcode": ["00000000"]}, {"accountnumber": ["1"]}]:
            with self.subTest(fields=fields), self.assertRaises(BankDataError):
                verify_account(fields, iban, parent=True)
        self.assertIsNone(verify_account({"localbankcode": [iban[4:12]], "localaccountnumber": [iban[12:] + "EUR"]}, iban, currency="EUR"))

    def test_statement_identity_ignores_source_order_only(self):
        row = {"amount": "1.00", "details": {"purpose": ["A"], "source": {"irrelevant": "a"}}}
        signature = statement_signature(row)
        self.assertEqual(signature, statement_signature({**row, "details": {"source": {"other": "b"}, "purpose": ["A"]}}))
        for changed in [{**row, "amount": "2.00"}, {**row, "details": {"purpose": ["B"]}}]:
            with self.subTest(changed=changed):
                self.assertNotEqual(signature, statement_signature(changed))
