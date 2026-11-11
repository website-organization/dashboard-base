import unittest
from datetime import date
from xml.etree.ElementTree import Element, SubElement, tostring

from app.bank_errors import BankDataError
from app.bank_statements import bank_statements

iban = "DE89370400440532013000"
first, last = date(2026, 1, 1), date(2026, 1, 31)


def statement_xml(changes=None):
    root = Element("ImExporterContext", type="group")
    account = SubElement(SubElement(root, "accountInfoList"), "accountInfo")
    SubElement(SubElement(account, "iban", type="var"), "value").text = iban
    transaction = SubElement(SubElement(account, "transactionList"), "transaction")
    fields = {"type": "statement", "status": "accepted", "date": "20260115", "value": "1/2:EUR", "purpose": "Eigene Testbuchung"}
    for name, value in {**fields, **(changes or {})}.items():
        SubElement(SubElement(transaction, name, type="var"), "value").text = value
    return root


def parse(root):
    return bank_statements(tostring(root), iban, first, last)


class BankXmlCases(unittest.TestCase):
    def test_booked_and_empty_configured_account(self):
        root = statement_xml({"valutaDate": "20260116"})
        row = parse(root)[0]
        self.assertEqual((row["amount"], row["currency"], row["booking_date"], row["value_date"]), ("0.50", "EUR", "2026-01-15", "2026-01-16"))
        self.assertEqual(row["reference"], "Eigene Testbuchung")
        self.assertEqual(row["details"]["purpose"], ["Eigene Testbuchung"])
        transactions = root.find("accountInfoList/accountInfo/transactionList")
        transactions.clear()
        self.assertEqual(parse(root), [])

    def test_unbooked_and_pending_not_imported(self):
        examples = [{"type": "notedStatement"}] + [
            {"status": status} for status in ["enqueued", "sending", "sent", "rejected", "pending", "revoked", "aborted", "error"]
        ]
        for changes in examples:
            with self.subTest(changes=changes):
                self.assertEqual(parse(statement_xml(changes)), [])
        for status in ["", "unknown", "none", "accepted", "autoReconciled", "manuallyReconciled"]:
            with self.subTest(status=status):
                self.assertEqual(len(parse(statement_xml({"status": status}))), 1)

    def test_invalid_transaction_and_date_window(self):
        for changes in [
            {"type": "transfer"},
            {"status": "foreign"},
            {"date": "20251231"},
            {"date": "20260201"},
            {"date": "20260229"},
            {"value": "1/3:EUR"},
            {"localIban": "DE00370400440532013000"},
            {"valutaDate": "20261301"},
        ]:
            with self.subTest(changes=changes), self.assertRaises(BankDataError):
                parse(statement_xml(changes))
        for value in ["20260101", "20260131"]:
            with self.subTest(date=value):
                self.assertEqual(parse(statement_xml({"date": value}))[0]["booking_date"], bank_date_expected(value))

    def test_invalid_account_and_transaction_structures(self):
        for location, change in [
            (".", "wrong-root"),
            (".", "missing-type"),
            (".", "missing-accounts"),
            ("accountInfoList", "empty-accounts"),
            ("accountInfoList", "wrong-account"),
            ("accountInfoList", "duplicate-account"),
            ("accountInfoList/accountInfo", "missing-transactions"),
            ("accountInfoList/accountInfo", "duplicate-transactions"),
            ("accountInfoList/accountInfo/transactionList", "wrong-transaction"),
        ]:
            with self.subTest(change=change), self.assertRaises(BankDataError):
                root = statement_xml()
                node = root if location == "." else root.find(location)
                if change == "wrong-root":
                    root.tag = "Wrong"
                elif change == "missing-type":
                    root.attrib.clear()
                elif change == "missing-accounts":
                    root.clear()
                    root.set("type", "group")
                elif change == "empty-accounts":
                    node.clear()
                elif change in {"wrong-account", "wrong-transaction"}:
                    node[0].tag = "Wrong"
                elif change == "duplicate-account":
                    SubElement(node, "accountInfo")
                elif change == "missing-transactions":
                    node.remove(node.find("transactionList"))
                elif change == "duplicate-transactions":
                    SubElement(node, "transactionList")
                parse(root)

    def test_xml_entities_and_malformed_input_rejected(self):
        for content in [b"not-xml", b"<x>", b'<!DOCTYPE x [<!ENTITY own "unsafe">]><x>&own;</x>', b"x" * (16 * 1024 * 1024 + 1)]:
            with self.subTest(bytes=len(content)), self.assertRaises(BankDataError):
                bank_statements(content, iban, first, last)

    def test_transaction_and_reference_size_limits(self):
        root = statement_xml({"type": "notedStatement"})
        transactions = root.find("accountInfoList/accountInfo/transactionList")
        entry = transactions[0]
        transactions.extend(entry for _ in range(9999))
        self.assertEqual(parse(root), [])
        transactions.append(entry)
        with self.assertRaises(BankDataError):
            parse(root)
        self.assertEqual(len(parse(statement_xml({"purpose": "x" * 16384}))[0]["reference"]), 16384)
        with self.assertRaises(BankDataError):
            parse(statement_xml({"purpose": "x" * 16385}))


def bank_date_expected(value):
    return value[:4] + "-" + value[4:6] + "-" + value[6:]
