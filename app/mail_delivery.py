import hashlib
from contextlib import contextmanager
from datetime import UTC, datetime

from sqlalchemy import select, text

from app.build_progress import check_job_lease
from app.database import database
from app.gmail_client import GmailClient
from app.interactive_mail import interactive_mail_delivery
from app.mail_context import mail_context, mail_identity
from app.mail_errors import MailContextUnavailable, MailDeliveryUncertain, MailProviderError
from app.mail_message import mail_fingerprint
from app.mail_prepare import prepare_delivery, prepare_draft, refresh_delivery
from app.mail_state import mark_sent, reconcile_sent, save_delivery
from app.mock_run_mail import mock_invoice_delivery
from app.models import MailDelivery


@contextmanager
def mail_lock(key):
    identifier = int.from_bytes(hashlib.sha256(key.encode()).digest()[:4], "big") & 0x7FFFFFFF
    with database.engine.connect() as connection:
        acquired = connection.scalar(text("SELECT pg_try_advisory_lock(805122, :identifier)"), {"identifier": identifier})
        connection.commit()
        if not acquired:
            raise MailContextUnavailable("Diese E-Mail wird bereits bearbeitet")
        try:
            yield
        finally:
            try:
                connection.execute(text("SELECT pg_advisory_unlock(805122, :identifier)"), {"identifier": identifier})
                connection.commit()
            except Exception:
                connection.invalidate()
                raise


def dispatch_delivery(client, delivery, payload, customer):
    if delivery.status == "SENT":
        return
    if client.email != delivery.sender or hashlib.sha256(delivery.content).hexdigest() != delivery.content_sha256:
        raise MailContextUnavailable("Postfach oder gespeicherter Mailinhalt wurde geändert")
    if reconcile_sent(client, delivery):
        return
    if delivery.status == "UNCERTAIN" and delivery.attempted_at is None and not delivery.provider_draft_id:
        prepare_draft(client, delivery)
    if delivery.status in {"SENDING", "UNCERTAIN"}:
        save_delivery(delivery, "UNCERTAIN")
        raise MailDeliveryUncertain("Versandstatus muss vor einem erneuten Sendeversuch geklärt werden")
    database.session.expire_all()
    check_job_lease()
    current = mail_context(payload, customer)
    if current[4] != delivery.context:
        refresh_delivery(client, delivery, payload, customer)
    if not delivery.provider_draft_id:
        prepare_draft(client, delivery)
    try:
        if mail_fingerprint(client.draft_content(delivery.provider_draft_id)) != mail_fingerprint(delivery.content):
            raise MailContextUnavailable("Gmail-Entwurf wurde geändert")
    except MailProviderError as error:
        if error.status == 404:
            save_delivery(delivery, "UNCERTAIN", error)
            raise MailDeliveryUncertain("Vorbereiteter Gmail-Entwurf fehlt; Versandstatus ist unklar") from None
        raise
    check_job_lease()
    database.session.expire_all()
    if mail_context(payload, customer)[4] != delivery.context:
        raise MailContextUnavailable("Mailfreigabe wurde während der Vorbereitung geändert")
    delivery.attempted_at = datetime.now(UTC)
    save_delivery(delivery, "SENDING")
    try:
        result = client.send_draft(delivery.provider_draft_id)
        if not isinstance(result.get("id"), str) or not result["id"]:
            raise MailProviderError()
    except MailProviderError as error:
        save_delivery(delivery, "PREPARED" if error.status in {400, 401, 403, 429} else "UNCERTAIN", error)
        raise
    mark_sent(delivery, result["id"])


def deliver_mail(payload):
    key, customer = mail_identity(payload)
    with mail_lock(key):
        if interactive_mail_delivery(payload, key, customer):
            return
        if mock_invoice_delivery(payload, customer):
            return
        existing = database.session.scalar(select(MailDelivery).where(MailDelivery.business_key == key))
        if existing and existing.status == "SENT":
            return
        check_job_lease()
        client = GmailClient()
        delivery = prepare_delivery(payload, key, customer, client)
        try:
            dispatch_delivery(client, delivery, payload, customer)
        except Exception as error:
            database.session.rollback()
            check_job_lease(lock=True)
            delivery.last_error = type(error).__name__
            database.session.commit()
            raise
