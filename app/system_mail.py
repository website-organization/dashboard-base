import hashlib
import secrets
from datetime import UTC, datetime

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.gmail_client import GmailClient
from app.hosting_overview import hosting_overview
from app.job_deferred import JobDeferred
from app.mail_delivery import mail_lock
from app.mail_errors import MailContextUnavailable, MailDeliveryUncertain, MailProviderError
from app.mail_message import mail_content, mail_fingerprint
from app.mail_prepare import prepare_draft
from app.mail_state import mark_sent, reconcile_sent, save_delivery
from app.models import HostingAlert, HostingServer, SystemMail


def warning_current(delivery):
    database.session.expire_all()
    check_job_lease()
    alert = database.session.get(HostingAlert, delivery.alert_id)
    if not alert or not alert.active or alert.episode != delivery.episode:
        return False
    servers = list(database.session.scalars(select(HostingServer).where(HostingServer.role == "PRODUCTION")))
    overview = hosting_overview(servers)
    if overview["state"] in {"UNKNOWN", "FAULT", "BUSY"}:
        raise JobDeferred("HOSTING_MEASUREMENT_PENDING", 30)
    return overview["state"] in {"PREPARE", "EXHAUSTED"}


def prepare_system_mail(delivery, client):
    if delivery.status != "QUEUED":
        return
    delivery.sender = client.email
    delivery.message_id = "<website-system-" + secrets.token_hex(16) + "@bievjucs-websites.de>"
    delivery.content = mail_content(client.email, delivery.recipient, delivery.subject, delivery.message, delivery.message_id, datetime.now(UTC))
    delivery.content_sha256 = hashlib.sha256(delivery.content).hexdigest()
    save_delivery(delivery, "PREPARED")


def dispatch_system_mail(client, delivery):
    prepare_system_mail(delivery, client)
    if client.email != delivery.sender or hashlib.sha256(delivery.content).hexdigest() != delivery.content_sha256:
        raise MailContextUnavailable("Postfach oder gespeicherte Warnmail wurde geändert")
    if reconcile_sent(client, delivery):
        return
    if delivery.status == "UNCERTAIN" and delivery.attempted_at is None and not delivery.provider_draft_id:
        prepare_draft(client, delivery)
    if delivery.status in {"SENDING", "UNCERTAIN"}:
        save_delivery(delivery, "UNCERTAIN")
        raise MailDeliveryUncertain("Warnmailversand muss vor einem erneuten Sendeversuch geklärt werden")
    if not warning_current(delivery):
        save_delivery(delivery, "CANCELLED")
        return
    if not delivery.provider_draft_id:
        prepare_draft(client, delivery)
    try:
        if mail_fingerprint(client.draft_content(delivery.provider_draft_id)) != mail_fingerprint(delivery.content):
            raise MailContextUnavailable("Gmail-Warnentwurf wurde geändert")
    except MailProviderError as error:
        if error.status == 404:
            save_delivery(delivery, "UNCERTAIN", error)
            raise MailDeliveryUncertain("Vorbereiteter Warnentwurf fehlt; Versandstatus unklar") from None
        raise
    if not warning_current(delivery):
        save_delivery(delivery, "CANCELLED")
        return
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


def deliver_system_mail(payload):
    if not isinstance(payload, dict) or set(payload) != {"notification_id"} or type(payload["notification_id"]) is not int:
        raise MailContextUnavailable("Eindeutiger Systemmailauftrag erforderlich")
    delivery = database.session.get(SystemMail, payload["notification_id"])
    if not delivery:
        raise MailContextUnavailable("Gespeicherte Systemmail fehlt")
    with mail_lock(delivery.business_key):
        database.session.refresh(delivery)
        if delivery.status in {"SENT", "CANCELLED"}:
            return
        if delivery.status == "QUEUED" and not warning_current(delivery):
            save_delivery(delivery, "CANCELLED")
            return
        check_job_lease()
        try:
            dispatch_system_mail(GmailClient(), delivery)
        except Exception as error:
            database.session.rollback()
            check_job_lease(lock=True)
            delivery.last_error = type(error).__name__
            database.session.commit()
            raise
