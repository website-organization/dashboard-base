from datetime import UTC, datetime
from decimal import Decimal

from flask import g
from sqlalchemy import select

from app.database import database
from app.domain_requests import request_customer_domain
from app.models import AuditLog, Customer, Invoice, Payment
from app.payment_lock import PaymentDataError
from app.payment_matching import invoice_problem, verified_transaction
from app.portal_subscription import ensure_subscription


def refund_links(payments, transactions):
    used = set()
    for refund in sorted((entry for entry in payments if entry.amount < 0), key=lambda entry: entry.id):
        transaction = transactions[refund.id]
        counterparty = transaction.details.get("remoteIban")
        candidates = [
            entry
            for entry in payments
            if entry.amount == -refund.amount
            and entry.id not in used
            and counterparty
            and transactions[entry.id].details.get("remoteIban") == counterparty
            and transactions[entry.id].booking_date <= transaction.booking_date
        ]
        identifiers = {candidate.id for candidate in candidates}
        identifier = refund.reverses_id if refund.reverses_id in identifiers else candidates[0].id if len(candidates) == 1 else None
        if refund.reverses_id != identifier:
            refund.reverses_id = identifier
            refund.version += 1
        if identifier:
            used.add(identifier)


def reconcile_invoice(invoice_id, actor_id=None):
    invoice = database.session.get(Invoice, invoice_id)
    if invoice is None:
        raise PaymentDataError("Rechnung für den Zahlungsabgleich fehlt")
    customer = database.session.scalar(select(Customer).where(Customer.id == invoice.customer_id).with_for_update())
    invoice = database.session.scalar(select(Invoice).where(Invoice.id == invoice_id).with_for_update())
    if invoice_problem(invoice):
        raise PaymentDataError("Bestätigter Auftrag und unveränderte Rechnung sind für den Zahlungsabgleich erforderlich")
    payments = database.session.scalars(select(Payment).where(Payment.invoice_id == invoice.id).order_by(Payment.id).with_for_update()).all()
    if any(payment.currency != "EUR" or payment.status not in {"MATCHED", "REFUND"} for payment in payments):
        raise PaymentDataError("Rechnung enthält keine eindeutig bestätigten EUR-Zahlungen")
    transactions = {payment.id: verified_transaction(payment) for payment in payments}
    amount = sum((payment.amount for payment in payments), Decimal("0.00"))
    status = "PAID" if amount >= invoice.amount else "PARTIAL" if amount > 0 else "REVERSED" if any(p.amount < 0 for p in payments) else "OPEN"
    previous = invoice.status
    if invoice.status != status or invoice.received_amount != amount:
        invoice.status, invoice.received_amount = status, amount
        database.session.add(AuditLog(actor_id=actor_id, action="INVOICE_PAYMENT_" + status, entity=f"invoice:{invoice.id}"))
    invoice.payment_checked_at = datetime.now(UTC)
    ensure_subscription(invoice)
    if status != "PAID" and customer.live:
        customer.live = False
        database.session.add(AuditLog(actor_id=actor_id, action="CUSTOMER_PAYMENT_WITHDRAWN", entity=f"customer:{customer.id}"))
    if previous == "PAID" and status != "PAID" and g.get("job_envelope"):
        from app.models import JobLog

        database.session.add(JobLog(job_id=g.job_envelope["id"], event="PAYMENT:COVERAGE_WITHDRAWN"))
    refund_links(payments, transactions)
    if (previous == "PAID") != (status == "PAID"):
        request_customer_domain(customer)
