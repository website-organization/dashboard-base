from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.models import BankTransaction, Invoice, Payment
from app.payment_balance import reconcile_invoice
from app.payment_lock import PaymentDataError, payment_lock
from app.payment_matching import automatic_assignment, imported_payment


def match_payments(payload):
    if not isinstance(payload, dict) or set(payload) not in [set(), {"invoice_id"}]:
        raise PaymentDataError("Zahlungsabgleich benötigt einen eindeutigen Auftragskontext")
    if payload and (type(payload["invoice_id"]) is not int or payload["invoice_id"] < 1):
        raise PaymentDataError("Rechnungs-ID für den Zahlungsabgleich ist ungültig")
    with payment_lock():
        check_job_lease()
        invoice = database.session.get(Invoice, payload["invoice_id"]) if payload else None
        if payload and invoice is None:
            raise PaymentDataError("Rechnung für den Zahlungsabgleich fehlt")
        affected = set()
        transactions = database.session.scalars(
            select(BankTransaction)
            .outerjoin(Payment, Payment.bank_transaction_id == BankTransaction.id)
            .where(Payment.id.is_(None))
            .order_by(BankTransaction.booking_date, BankTransaction.id)
        )
        for transaction in transactions:
            check_job_lease()
            affected.update(automatic_assignment(imported_payment(transaction)))
        query = select(Payment).where(Payment.invoice_id.is_(None), Payment.assignment_source != "MANUAL")
        if invoice:
            query = query.where(Payment.reference.ilike("%" + invoice.reference + "%"))
        for payment in database.session.scalars(query.order_by(Payment.id).with_for_update()):
            affected.update(automatic_assignment(payment))
        database.session.flush()
        for identifier in sorted(affected):
            reconcile_invoice(identifier)
        check_job_lease(lock=True)
        database.session.commit()
