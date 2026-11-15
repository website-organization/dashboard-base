from datetime import UTC
from decimal import Decimal

from sqlalchemy import select

from app.database import database
from app.models import BankTransaction, Customer, Invoice, MailDelivery
from app.payment_inventory import referenced_invoice


def payment_record(payment):
    transaction = database.session.get(BankTransaction, payment.bank_transaction_id)
    invoice = database.session.get(Invoice, payment.invoice_id) if payment.invoice_id else None
    excess = max(invoice.received_amount - invoice.amount, Decimal("0")) if invoice else Decimal("0")
    review = payment.status == "UNMATCHED" or payment.status == "REFUND" and not payment.reverses_id or bool(excess)
    reference = referenced_invoice(payment)
    customer = database.session.get(Customer, reference.customer_id) if reference else None
    delivery = (
        database.session.scalar(
            select(MailDelivery.id)
            .where(
                MailDelivery.customer_id == reference.customer_id,
                MailDelivery.template == "INVOICE",
                MailDelivery.status == "SENT",
                MailDelivery.context["invoice_id"].as_integer() == reference.id,
            )
            .order_by(MailDelivery.sent_at.desc(), MailDelivery.id.desc())
            .limit(1)
        )
        if reference
        else None
    )
    return {
        "customer_id": customer.access_code if customer else None,
        "invoice_delivery_id": delivery,
        "id": payment.id,
        "simulated": transaction.account == "MOCK-ACCEPTANCE-LEDGER",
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
