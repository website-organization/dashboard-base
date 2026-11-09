from datetime import UTC, datetime

from sqlalchemy import delete, select

from app.database import database
from app.mock_reset_jobs import case_jobs
from app.mock_reset_state import reset_guard
from app.models import (
    AuditLog,
    BankAccount,
    BankTransaction,
    Customer,
    CustomerOrder,
    CustomerSubscription,
    Domain,
    HostingReservation,
    Invoice,
    Job,
    JobLog,
    LeadDecision,
    MailDelivery,
    MailReceipt,
    PortalAcceptance,
    PortalRequest,
    PortalUpload,
    PreviewTicket,
    Target,
    UpdateRequest,
    WebsiteAsset,
    WebsiteBuild,
    WebsiteHealth,
)


def reset_case_database(case_id):
    with reset_guard(case_id) as (case, site, customer):
        if customer:
            if case.stage != "RESET_DATABASE":
                raise ValueError("Eigene Dateien und Produktivroute müssen vor Datenbankbereinigung entfernt sein")
            customer_id = customer.id
            builds = list(database.session.scalars(select(WebsiteBuild.id).where(WebsiteBuild.customer_id == customer_id)))
            updates = list(database.session.scalars(select(UpdateRequest.id).where(UpdateRequest.customer_id == customer_id)))
            requests = list(database.session.scalars(select(PortalRequest.id).where(PortalRequest.customer_id == customer_id)))
            jobs = list(database.session.scalars(case_jobs(customer_id)))
            if any(job.status == "RUNNING" for job in jobs):
                raise ValueError("Mock-Geschäftsauftrag ist noch aktiv")
            case.customer_id, case.invoice_id, case.transaction_id = None, None, None
            database.session.flush()
            foreign_receipt = select(MailReceipt.id).where(MailReceipt.update_request_id.in_(updates), MailReceipt.customer_id != customer_id)
            if database.session.scalar(foreign_receipt):
                raise ValueError("Fremder Mailnachweis verweist auf eigene Mock-Änderung")
            statements = [
                delete(JobLog).where(JobLog.job_id.in_([job.id for job in jobs])),
                delete(Job).where(Job.id.in_([job.id for job in jobs])),
                delete(PortalUpload).where(PortalUpload.request_id.in_(requests)),
                delete(PortalRequest).where(PortalRequest.id.in_(requests)),
                delete(PortalAcceptance).where(PortalAcceptance.customer_id == customer_id),
                delete(PreviewTicket).where(PreviewTicket.customer_id == customer_id),
                delete(WebsiteAsset).where(WebsiteAsset.build_id.in_(builds)),
                delete(MailReceipt).where(MailReceipt.customer_id == customer_id),
                delete(MailDelivery).where(MailDelivery.customer_id == customer_id),
                delete(WebsiteBuild).where(WebsiteBuild.id.in_(builds)),
                delete(UpdateRequest).where(UpdateRequest.id.in_(updates)),
                delete(CustomerSubscription).where(CustomerSubscription.customer_id == customer_id),
                delete(Invoice).where(Invoice.customer_id == customer_id),
                delete(CustomerOrder).where(CustomerOrder.customer_id == customer_id),
                delete(HostingReservation).where(HostingReservation.customer_id == customer_id),
                delete(Domain).where(Domain.customer_id == customer_id),
                delete(WebsiteHealth).where(WebsiteHealth.slug == case.slug),
                delete(Customer).where(Customer.id == customer_id),
            ]
            for statement in statements:
                database.session.execute(statement.execution_options(synchronize_session=False))
        target = database.session.get(Target, site.target_id)
        target.telephone_status, target.email_approved, target.consent_at = "NOT_CALLED", False, None
        database.session.execute(delete(LeadDecision).where(LeadDecision.target_id == target.id, LeadDecision.freelancer_id == site.freelancer_id))
        case.stage = "RESET_COMPLETE"
        case.report = {**case.report, "reset_completed_at": datetime.now(UTC).isoformat()}
        database.session.execute(
            delete(BankAccount).where(
                BankAccount.iban == "MOCK-ACCEPTANCE-LEDGER", ~select(BankTransaction.id).where(BankTransaction.account == BankAccount.iban).exists()
            )
        )
        database.session.add(AuditLog(action="MOCK_CASE_RESET", entity="mock-case:" + str(case.id)))
