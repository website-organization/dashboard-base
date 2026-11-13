import hashlib
from types import SimpleNamespace

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.gmail_credentials import gmail_credentials
from app.interactive_definition import interactive_control, interactive_slug, interactive_terminal
from app.mail_errors import MailContextUnavailable
from app.mail_prepare import fill_delivery
from app.mail_state import assign_sent
from app.mock_run_state import owned_run_site
from app.models import MailDelivery, MockRun, MockRunSite, MockSite


def interactive_mail_delivery(payload, key, customer):
    site = database.session.scalar(select(MockSite).where(MockSite.target_id == customer.target_id))
    if site is None or site.slug != interactive_slug:
        return False
    identifier = database.session.scalar(select(MockRunSite.id).join(MockRun).where(MockRunSite.slug == site.slug, MockRun.active_slot == 1))
    if identifier is None:
        raise MailContextUnavailable("Interaktive Testmails dürfen niemals extern versendet werden")
    case, run, _, owned_customer = owned_run_site(identifier, locked=True)
    control = interactive_control(run.report)
    if not control or run.status == "RESETTING" or control["status"] in interactive_terminal | {"CLEANING"}:
        raise MailContextUnavailable("Interaktiver Mailversand wurde beendet")
    if not owned_customer or owned_customer.id != customer.id:
        raise MailContextUnavailable("Interaktive Testmail gehört nicht zum eigenen Lauf")
    delivery = database.session.scalar(select(MailDelivery).where(MailDelivery.business_key == key))
    if delivery is None:
        delivery = MailDelivery(business_key=key, customer_id=customer.id, template=payload["template"])
        fill_delivery(delivery, payload, customer, SimpleNamespace(email=gmail_credentials()["email"]))
        delivery.context = {**delivery.context, "interactive_test": {"run_id": run.id, "external_delivery": "SIMULATED"}}
        database.session.add(delivery)
        database.session.flush()
        assign_sent(delivery, "simulated-interactive-" + str(delivery.id))
    elif (
        delivery.customer_id != customer.id
        or delivery.status != "SENT"
        or delivery.context.get("interactive_test") != {"run_id": run.id, "external_delivery": "SIMULATED"}
        or hashlib.sha256(delivery.content).hexdigest() != delivery.content_sha256
    ):
        raise MailContextUnavailable("Gespeicherte interaktive Testmail besitzt keinen unveränderten eigenen Nachweis")
    if payload["template"] == "INVOICE":
        if case.invoice_id != payload["invoice_id"]:
            raise MailContextUnavailable("Interaktive Rechnungszuordnung stimmt nicht überein")
        case.invoice_message, case.invoice_message_sha256 = delivery.content, delivery.content_sha256
        case.report = {**case.report, "invoice_delivery": {"status": "MOCKED", "delivery_id": delivery.id}}
    check_job_lease(lock=True)
    database.session.commit()
    return True
