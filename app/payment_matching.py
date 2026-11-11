import hashlib
import re
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.database import database
from app.mock_payment_boundary import mock_payment_allowed
from app.models import BankTransaction, CustomerOrder, Invoice, Payment
from app.payment_lock import PaymentDataError


def invoice_problem(invoice):
    if invoice is None:
        return "UNKNOWN_INVOICE"
    order = database.session.scalar(select(CustomerOrder).where(CustomerOrder.customer_id == invoice.customer_id))
    if order is None or not order.confirmed_at or order.invoice_amount != invoice.amount or invoice.amount <= 0:
        return "INVALID_ORDER"
    if not invoice.document or not invoice.document_sha256 or not isinstance(invoice.snapshot, dict):
        return "NO_DOCUMENT"
    if hashlib.sha256(invoice.document).hexdigest() != invoice.document_sha256 or invoice.snapshot.get("reference") != invoice.reference:
        return "INVALID_DOCUMENT"
    amount = invoice.snapshot.get("gross_amount")
    if type(amount) not in {str, int, float, Decimal}:
        return "INVALID_DOCUMENT"
    try:
        if Decimal(amount) != invoice.amount:
            return "INVALID_DOCUMENT"
    except (KeyError, InvalidOperation, TypeError):
        return "INVALID_DOCUMENT"
    return None


def matching_invoice(payment, transaction):
    if payment.currency != "EUR":
        return None, "WRONG_CURRENCY"
    if not payment.amount:
        return None, "ZERO_AMOUNT"
    references = set(re.findall(r"(?<![A-Z0-9-])SW-\d{4}-\d{7,}(?![A-Z0-9-])", payment.reference.upper()))
    if len(references) != 1:
        return None, "AMBIGUOUS_REFERENCE" if references else "NO_REFERENCE"
    invoice = database.session.scalar(select(Invoice).where(Invoice.reference == references.pop()))
    problem = invoice_problem(invoice)
    if problem:
        return None, problem
    if not mock_payment_allowed(invoice, transaction):
        return None, "MOCK_PAYMENT_BOUNDARY"
    if transaction.booking_date < invoice.created_at.astimezone(ZoneInfo("Europe/Berlin")).date():
        return None, "BEFORE_INVOICE"
    return invoice.id, None


def imported_payment(transaction):
    payment = database.session.scalar(select(Payment).where(Payment.bank_transaction_id == transaction.id).with_for_update())
    if payment is None:
        payment = Payment(
            bank_transaction_id=transaction.id, amount=transaction.amount, currency=transaction.currency, reference=transaction.reference
        )
        database.session.add(payment)
        database.session.flush()
    if (payment.amount, payment.currency, payment.reference) != (transaction.amount, transaction.currency, transaction.reference):
        raise PaymentDataError("Zahlungsdaten widersprechen der importierten Bankbuchung")
    return payment


def verified_transaction(payment):
    transaction = database.session.get(BankTransaction, payment.bank_transaction_id)
    if transaction is None or (payment.amount, payment.currency, payment.reference) != (
        transaction.amount,
        transaction.currency,
        transaction.reference,
    ):
        raise PaymentDataError("Zahlungsdaten widersprechen der unveränderten Bankbuchung")
    return transaction


def payment_status(payment):
    if payment.invoice_id is None:
        return "IGNORED" if payment.assignment_source == "MANUAL" else "UNMATCHED"
    return "REFUND" if payment.amount < 0 else "MATCHED"


def assign_payment(payment, invoice_id, source, reason):
    before = (payment.invoice_id, payment.assignment_source, payment.review_reason, payment.status)
    if payment.invoice_id != invoice_id:
        payment.reverses_id = None
    payment.invoice_id, payment.assignment_source, payment.review_reason = invoice_id, source, reason
    payment.status = payment_status(payment)
    if before != (payment.invoice_id, payment.assignment_source, payment.review_reason, payment.status):
        payment.version += 1
        return True
    return False


def automatic_assignment(payment):
    previous = payment.invoice_id
    transaction = verified_transaction(payment)
    if payment.assignment_source != "MANUAL":
        invoice_id, reason = matching_invoice(payment, transaction)
        changed = assign_payment(payment, invoice_id, "AUTOMATIC" if invoice_id else "NONE", reason)
        if changed:
            from app.models import AuditLog

            database.session.add(AuditLog(action="PAYMENT_AUTOMATCHED" if invoice_id else "PAYMENT_REVIEW_REQUIRED", entity=f"payment:{payment.id}"))
    return {identifier for identifier in [previous, payment.invoice_id] if identifier is not None}
