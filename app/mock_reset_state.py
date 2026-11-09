from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.customer_identity import new_customer_code
from app.database import database
from app.domain_completion import completed_domain
from app.domain_requests import request_domain_publish
from app.mock_reset_evidence import build_reset_evidence
from app.mock_reset_jobs import cancel_case_jobs
from app.mock_run_checks import waiting
from app.mock_run_state import owned_run_site
from app.models import BankTransaction, Customer, Domain, Invoice, Job, Payment
from app.payment_balance import reconcile_invoice
from app.payment_lock import payment_lock


@contextmanager
def reset_guard(case_id):
    case, run, site, customer = owned_run_site(case_id, locked=True)
    if run.status != "RESETTING":
        raise ValueError("Eigener Mock-Testlauf befindet sich nicht im Zurücksetzen")
    check_job_lease(lock=True)
    yield case, site, customer
    check_job_lease(lock=True)
    database.session.commit()


def prepare_case_reset(case_id):
    with payment_lock(), reset_guard(case_id) as (case, site, customer):
        if case.stage.startswith("RESET_"):
            return
        if customer is None:
            if database.session.scalar(select(Customer.id).where(Customer.target_id == site.target_id)):
                raise ValueError("Nicht zugeordneter Kunde darf durch Mock-Reset nicht übernommen werden")
            case.stage = "RESET_DATABASE"
            return
        case.report = {**case.report, "build_diagnostics": build_reset_evidence(customer.id)}
        cancel_case_jobs(customer.id)
        customer.access_code = new_customer_code()
        invoice = database.session.get(Invoice, case.invoice_id) if case.invoice_id else None
        if invoice:
            payments = list(database.session.scalars(select(Payment).where(Payment.invoice_id == invoice.id).with_for_update()))
            if any(payment.bank_transaction_id != case.transaction_id for payment in payments):
                raise ValueError("Mock-Rechnung enthält fremde Zahlungen; keine automatische Bereinigung")
            transaction = database.session.get(BankTransaction, case.transaction_id) if case.transaction_id else None
            if transaction and transaction.details != {"source": "ADMIN_MOCK_ACCEPTANCE", "run_id": case.run_id, "case_id": case.id}:
                raise ValueError("Mock-Buchung besitzt keinen unveränderten eigenen Nachweis")
            for payment in payments:
                database.session.delete(payment)
            case.transaction_id = None
            database.session.flush()
            if transaction:
                database.session.delete(transaction)
            database.session.flush()
            reconcile_invoice(invoice.id)
        customer.demo_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id))
        if domain:
            payload = {"domain_id": domain.id, "generation": domain.publish_generation}
            pending = database.session.scalar(
                select(Job.id).where(Job.kind == "PUBLISH", Job.payload == payload, Job.status.in_(["PENDING", "RUNNING"]))
            )
            if not pending:
                domain.dns_ready = False
                request_domain_publish(customer, domain, force=True)
        case.stage = "RESET_DOMAIN"


def reset_domain(case_id):
    with reset_guard(case_id) as (case, _, customer):
        domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id)) if customer else None
        if domain:
            intent = (domain.publish_request or {}).get("intent")
            if not intent or intent["enabled"]:
                raise ValueError("Mock-Produktivroute besitzt keinen Deaktivierungsauftrag")
            waiting(completed_domain(customer, domain, intent), "PUBLISH", {"domain_id": domain.id, "generation": domain.publish_generation})
            domain.active_publication = None
        case.stage = "RESET_FILES"
