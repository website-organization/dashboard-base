import re
from datetime import date
from decimal import Decimal
from fractions import Fraction

from defusedxml.ElementTree import fromstring

from app.bank_errors import BankDataError


def variables(node):
    values = {}
    for child in node:
        if child.attrib.get("type") != "var":
            continue
        name = child.tag.lower()
        if name in values or any(value.tag != "value" or list(value) for value in child):
            raise BankDataError("Umsatzfelder sind nicht eindeutig")
        values[name] = [value.text or "" for value in child]
    return values


def single(fields, name):
    values = fields.get(name.lower(), [])
    if len(values) > 1:
        raise BankDataError("Einzelnes Umsatzfeld enthält mehrere Werte")
    return values[0] if values else ""


def bank_date(value):
    if not re.fullmatch(r"\d{8}", value):
        raise BankDataError("Buchungsdatum fehlt oder ist ungültig")
    try:
        return date(int(value[:4]), int(value[4:6]), int(value[6:])).isoformat()
    except ValueError:
        raise BankDataError("Buchungsdatum ist ungültig") from None


def bank_amount(value):
    if len(value) > 100 or not re.fullmatch(r"[+-]?\d+(?:/\d+|\.\d+)?:[A-Z]{3}", value):
        raise BankDataError("Betrag oder Währung ist ungültig")
    number, currency = value.split(":")
    try:
        cents = Fraction(number) * 100
    except (ValueError, ZeroDivisionError):
        raise BankDataError("Bankbetrag ist ungültig") from None
    if cents.denominator != 1 or abs(cents.numerator) >= 10**18:
        raise BankDataError("Bankbetrag benötigt eine eindeutige Cent-Summe im Wertebereich")
    return f"{Decimal(cents.numerator) / 100:.2f}", currency


def verify_account(fields, iban, parent=False, currency=None):
    local = single(fields, "iban" if parent else "localIban")
    bank = single(fields, "bankCode" if parent else "localBankCode")
    number = single(fields, "accountNumber" if parent else "localAccountNumber")
    if not parent and currency and bank == iban[4:12] and number == iban[12:] + currency:
        number = number[:-3]
    if local and local != iban or bank and bank != iban[4:12] or number and number.lstrip("0") != iban[12:].lstrip("0"):
        raise BankDataError("Bankabruf enthält ein anderes Konto")
    if parent and not local and not (bank and number):
        raise BankDataError("Bankabruf ist keinem eindeutigen Konto zugeordnet")


def transaction_record(node, iban, first_date, last_date):
    fields = variables(node)
    if single(fields, "type") == "notedStatement":
        return None
    if single(fields, "type") != "statement":
        raise BankDataError("Bankabruf enthält keine gebuchte Kontobewegung")
    if single(fields, "status") in {"enqueued", "sending", "sent", "rejected", "pending", "revoked", "aborted", "error"}:
        return None
    if single(fields, "status") not in {"", "unknown", "none", "accepted", "autoReconciled", "manuallyReconciled"}:
        raise BankDataError("Bankabruf enthält einen unbekannten Buchungszustand")
    amount, currency = bank_amount(single(fields, "value"))
    verify_account(fields, iban, currency=currency)
    booked = bank_date(single(fields, "date"))
    if not first_date.isoformat() <= booked <= last_date.isoformat():
        raise BankDataError("Buchung liegt außerhalb des angeforderten Zeitraums")
    value_date = single(fields, "valutaDate")
    names = [
        "fiId",
        "bankReference",
        "customerReference",
        "endToEndReference",
        "remoteIban",
        "remoteBic",
        "remoteBankCode",
        "remoteAccountNumber",
        "remoteName",
        "purpose",
        "transactionCode",
        "transactionText",
        "textKey",
        "primanota",
    ]
    details = {name: fields.get(name.lower(), []) for name in names}
    reference = "\n".join(value for name in ["purpose", "customerReference", "endToEndReference", "bankReference"] for value in details[name])
    if any(len(value) > 16384 for values in details.values() for value in values) or len(reference) > 65536:
        raise BankDataError("Verwendungszweck ist zu groß")
    details["source"] = fields
    return {
        "booking_date": booked,
        "value_date": bank_date(value_date) if value_date else None,
        "amount": amount,
        "currency": currency,
        "reference": reference,
        "details": details,
    }


def bank_statements(content, iban, first_date, last_date):
    if len(content) > 16 * 1024 * 1024:
        raise BankDataError("Umsatzdatei ist zu groß")
    try:
        root = fromstring(content)
        if root.tag != "ImExporterContext" or root.attrib.get("type") != "group":
            raise BankDataError("AqBanking-Umsatzformat ist ungültig")
        if len(root.findall("accountInfoList")) != 1:
            raise BankDataError("Bankkontoliste ist nicht eindeutig")
        accounts = root.find("accountInfoList")
        if accounts is None or len(accounts) != 1:
            raise BankDataError("Bankabruf benötigt genau das konfigurierte Konto")
        rows = []
        for account in accounts:
            if account.tag != "accountInfo":
                raise BankDataError("Bankkontostruktur ist ungültig")
            verify_account(variables(account), iban, parent=True)
            if len(account.findall("transactionList")) != 1:
                raise BankDataError("Banktransaktionsliste ist nicht eindeutig")
            transactions = account.find("transactionList")
            if transactions is None or len(transactions) > 10000:
                raise BankDataError("Banktransaktionsliste fehlt oder ist zu groß")
            for transaction in transactions:
                if transaction.tag != "transaction":
                    raise BankDataError("Banktransaktionsstruktur ist ungültig")
                row = transaction_record(transaction, iban, first_date, last_date)
                if row is not None:
                    rows.append(row)
        return rows
    except BankDataError:
        raise
    except Exception:
        raise BankDataError("AqBanking-Umsatzdatei ist nicht lesbar") from None
