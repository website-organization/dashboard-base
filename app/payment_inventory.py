import re

from sqlalchemy import Text, column, func, or_, select
from sqlalchemy.dialects.postgresql import ARRAY

from app.database import database
from app.models import Invoice, Payment

reference_pattern = r"(?<![A-Z0-9-])SW-[0-9]{4}-[0-9]{7,}(?![A-Z0-9-])"


def payment_inventory_query():
    matches = func.regexp_matches(func.upper(Payment.reference), reference_pattern, "g")
    references = matches.table_valued(column("tokens", ARRAY(Text))).render_derived(name="invoice_references")
    distinct = select(func.count(func.distinct(references.c.tokens[1]))).correlate(Payment).scalar_subquery()
    first = func.substring(func.upper(Payment.reference), reference_pattern)
    return (
        select(Payment)
        .join(Invoice, Invoice.reference == first)
        .where(distinct == 1, or_(Payment.invoice_id.is_(None), Payment.invoice_id == Invoice.id))
    )


def referenced_invoice(payment):
    references = set(re.findall(reference_pattern, payment.reference.upper()))
    if len(references) != 1:
        return None
    invoice = database.session.scalar(select(Invoice).where(Invoice.reference == references.pop()))
    return invoice if invoice and payment.invoice_id in {None, invoice.id} else None
