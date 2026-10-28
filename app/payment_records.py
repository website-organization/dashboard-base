from datetime import UTC
from decimal import Decimal

from app.database import database
from app.models import BankTransaction, Invoice


def payment_record(payment):
    transaction = database.session.get(BankTransaction, payment.bank_transaction_id)
    invoice = database.session.get(Invoice, payment.invoice_id) if payment.invoice_id else None
    excess = max(invoice.received_amount - invoice.amount, Decimal("0")) if invoice else Decimal("0")
    review = payment.status == "UNMATCHED" or payment.status == "REFUND" and not payment.reverses_id or bool(excess)
    return {
        "id": payment.id,
        "version": payment.version,
        "amount": f"{payment.amount:.2f}",
        "currency": payment.currency,
        "reference": payment.reference,
        "booking_date": transaction.booking_date.isoformat(),
        "status": payment.status,
        "review_reason": payment.review_reason,
        "assignment_source": payment.assignment_source,
        "needs_review": review,
        "invoice_id": payment.invoice_id,
        "invoice_reference": invoice.reference if invoice else None,
        "invoice_status": invoice.status if invoice else None,
        "invoice_received_amount": f"{invoice.received_amount:.2f}" if invoice else None,
        "overpaid_amount": f"{excess:.2f}",
        "reverses_id": payment.reverses_id,
        "created_at": payment.created_at.astimezone(UTC).isoformat(),
    }
