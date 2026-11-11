import hashlib
from datetime import UTC, date, datetime
from decimal import Decimal

from app.database import database
from app.models import BankAccount, BankTransaction, CustomerOrder, Invoice
from integration.fixtures import approved_customer


def confirmed_invoice(index=1):
    customer = approved_customer(index)
    order = CustomerOrder(
        customer_id=customer.id,
        billing={"company_name": "Own integration"},
        terms_version="own-test-1",
        terms_text="Own isolated test terms",
        invoice_amount=Decimal("150.00"),
    )
    document = b"own immutable invoice bytes"
    reference = f"SW-2026-{index:07}"
    invoice = Invoice(
        customer_id=customer.id,
        reference=reference,
        amount=Decimal("150.00"),
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        document=document,
        document_sha256=hashlib.sha256(document).hexdigest(),
        snapshot={"reference": reference, "gross_amount": "150.00"},
    )
    database.session.add_all([order, invoice])
    database.session.commit()
    return customer, order, invoice


def booked_transaction(identifier, amount="150.00", reference="SW-2026-0000001", day=2, account="OWN-INTEGRATION-ACCOUNT"):
    if database.session.get(BankAccount, account) is None:
        database.session.add(BankAccount(iban=account, first_date=date(2026, 1, 1)))
        database.session.flush()
    transaction = BankTransaction(
        id=hashlib.sha256(f"own-{identifier}".encode()).hexdigest(),
        account=account,
        signature=hashlib.sha256(f"own-signature-{identifier}".encode()).hexdigest(),
        occurrence=1,
        booking_date=date(2026, 1, day),
        amount=Decimal(amount),
        currency="EUR",
        reference=reference,
        details={"remoteIban": ["OWN-COUNTERPARTY"]},
    )
    database.session.add(transaction)
    database.session.commit()
    return transaction


def statement_row():
    return {
        "booking_date": "2026-01-02",
        "value_date": "2026-01-02",
        "amount": "150.00",
        "currency": "EUR",
        "reference": "SW-2026-0000001",
        "details": {"remoteIban": ["OWN-COUNTERPARTY"], "source": "OWN-INTEGRATION"},
    }
