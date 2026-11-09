import hashlib

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.gmail_credentials import gmail_credentials
from app.mail_context import invoice_mail
from app.mail_errors import MailContextUnavailable
from app.mail_message import mail_content, mail_fingerprint
from app.mock_run_state import owned_run_site
from app.models import AuditLog, MockRunSite


def capture_mock_invoice(invoice):
    identifier = database.session.scalar(select(MockRunSite.id).where(MockRunSite.customer_id == invoice.customer_id))
    if identifier is None:
        return False
    case, run, _, customer = owned_run_site(identifier, locked=True)
    if run.status == "RESETTING" or case.invoice_id not in {None, invoice.id} or not customer:
        raise MailContextUnavailable("Mock-Rechnung gehört nicht zum aktiven Testauftrag")
    case.invoice_id = invoice.id
    return True


def mock_invoice_delivery(payload, customer):
    if payload["template"] != "INVOICE":
        return False
    identifier = database.session.scalar(select(MockRunSite.id).where(MockRunSite.customer_id == customer.id))
    if identifier is None:
        return False
    case, run, _, owned_customer = owned_run_site(identifier, locked=True)
    if run.status == "RESETTING" or case.invoice_id != payload["invoice_id"] or not owned_customer or owned_customer.id != customer.id:
        raise MailContextUnavailable("Rechnungsversand ist nicht für diesen Mock-Testschritt freigegeben")
    recipient, subject, message, attachment, context = invoice_mail(owned_customer, case.invoice_id)
    sender = gmail_credentials()["email"]
    message_id = f"<mock-invoice-{run.id}-{case.id}@bievjucs-websites.de>"
    content = mail_content(sender, recipient, subject, message, message_id, run.created_at, attachment)
    if len(content) > 8 * 1024 * 1024:
        raise MailContextUnavailable("Mock-Rechnungsnachricht überschreitet die zulässige Größe")
    previous = case.report.get("invoice_delivery")
    proof = {"status": "MOCKED", "context": context, "sender": sender, "recipient": recipient, "message_id": message_id}
    if previous:
        if (
            previous != proof
            or not case.invoice_message
            or hashlib.sha256(case.invoice_message).hexdigest() != case.invoice_message_sha256
            or mail_fingerprint(case.invoice_message) != mail_fingerprint(content)
        ):
            raise MailContextUnavailable("Gespeicherter Mock-Versandnachweis wurde verändert")
    else:
        case.invoice_message = content
        case.invoice_message_sha256 = hashlib.sha256(content).hexdigest()
        case.report = {**case.report, "invoice_delivery": proof}
        database.session.add(AuditLog(action="MOCK_INVOICE_DELIVERY", entity="mock-case:" + str(case.id)))
    check_job_lease(lock=True)
    database.session.commit()
    return True
