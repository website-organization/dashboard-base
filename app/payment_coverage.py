from sqlalchemy import select

from app.database import database
from app.models import Invoice
from app.payment_matching import invoice_problem


def domain_payment(customer):
    invoice = database.session.scalar(select(Invoice).where(Invoice.customer_id == customer.id))
    return bool(
        invoice
        and invoice.status == "PAID"
        and invoice.payment_checked_at
        and invoice.received_amount >= invoice.amount
        and invoice_problem(invoice) is None
    )
