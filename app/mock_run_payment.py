import hashlib
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.build_progress import check_job_lease
from app.database import database
from app.mock_run_state import owned_run_site
from app.models import AuditLog, BankAccount, BankTransaction, Invoice
from app.payment_balance import reconcile_invoice
from app.payment_lock import PaymentDataError, payment_lock
from app.payment_matching import automatic_assignment, imported_payment, invoice_problem


def pay_mock_invoice(case_id):
    with payment_lock():
        check_job_lease()
        case, run, _, customer = owned_run_site(case_id, locked=True)
        invoice = database.session.get(Invoice, case.invoice_id) if case.invoice_id else None
        if run.status == "RESETTING" or not customer or not invoice or invoice.customer_id != customer.id or invoice_problem(invoice):
            raise PaymentDataError("Unveränderte Rechnung der zugeordneten Mock-Testwebsite fehlt")
        identifier = hashlib.sha256(("mock-payment:" + run.id + ":" + str(case.id)).encode()).hexdigest()
        if case.transaction_id not in {None, identifier}:
            raise PaymentDataError("Mock-Zahlung besitzt eine widersprüchliche Buchungszuordnung")
        account = "MOCK-ACCEPTANCE-LEDGER"
        booking = max(run.created_at, invoice.created_at).astimezone(ZoneInfo("Europe/Berlin")).date()
        details = {"source": "ADMIN_MOCK_ACCEPTANCE", "run_id": run.id, "case_id": case.id}
        database.session.execute(insert(BankAccount).values(iban=account, first_date=booking).on_conflict_do_nothing())
        transaction = database.session.scalar(select(BankTransaction).where(BankTransaction.id == identifier).with_for_update())
        expected = {
            "account": account,
            "signature": identifier,
            "occurrence": 1,
            "booking_date": booking,
            "amount": invoice.amount,
            "currency": "EUR",
            "reference": invoice.reference,
            "details": details,
        }
        if transaction is None:
            transaction = BankTransaction(id=identifier, **expected)
            database.session.add(transaction)
            database.session.flush()
        elif any(getattr(transaction, key) != value for key, value in expected.items()):
            raise PaymentDataError("Gespeicherte Mock-Buchung wurde verändert")
        payment = imported_payment(transaction)
        if payment.invoice_id not in {None, invoice.id} or payment.assignment_source == "MANUAL":
            raise PaymentDataError("Mock-Buchung ist bereits einem fremden Vorgang zugeordnet")
        affected = automatic_assignment(payment)
        if affected - {invoice.id} or payment.invoice_id != invoice.id:
            raise PaymentDataError("Mock-Zahlung darf ausschließlich ihre eigene Rechnung ausgleichen")
        reconcile_invoice(invoice.id)
        if invoice.status != "PAID" or invoice.received_amount != invoice.amount:
            raise PaymentDataError("Die korrekte Mock-Überweisung wurde nicht vollständig zugeordnet")
        case.transaction_id = identifier
        if "payment" not in case.report:
            database.session.add(AuditLog(action="MOCK_PAYMENT_EVALUATED", entity="mock-case:" + str(case.id)))
        case.report = {
            **case.report,
            "payment": {
                "status": "MOCKED",
                "payment_id": payment.id,
                "transaction_id": identifier,
                "invoice_id": invoice.id,
                "amount": str(invoice.amount),
            },
        }
        check_job_lease(lock=True)
        database.session.commit()
        return payment.id
