from datetime import UTC, datetime

from flask import g

from app.build_progress import check_job_lease
from app.database import database
from app.mail_errors import MailDeliveryUncertain
from app.mail_message import mail_fingerprint
from app.models import AuditLog, JobLog


def save_delivery(delivery, status, error=None):
    check_job_lease(lock=True)
    delivery.status, delivery.last_error = status, type(error).__name__ if error else None
    envelope = g.get("job_envelope")
    if envelope:
        database.session.add(JobLog(job_id=envelope["id"], event="MAIL:" + status))
    database.session.commit()


def assign_sent(delivery, provider_id):
    delivery.provider_message_id = provider_id
    delivery.sent_at = datetime.now(UTC)
    delivery.status, delivery.last_error = "SENT", None
    user = g.get("user")
    database.session.add(AuditLog(actor_id=user.id if user else None, action="MAIL_SENT", entity=str(delivery.id)))


def mark_sent(delivery, provider_id):
    assign_sent(delivery, provider_id)
    save_delivery(delivery, "SENT")


def sent_message(client, delivery):
    provider_id = client.sent(delivery.message_id, delivery.content)
    if provider_id and mail_fingerprint(client.message_content(provider_id)) != mail_fingerprint(delivery.content):
        raise MailDeliveryUncertain("Versandnachweis passt nicht zum gespeicherten Inhalt")
    return provider_id


def reconcile_sent(client, delivery):
    try:
        provider_id = sent_message(client, delivery)
    except MailDeliveryUncertain:
        save_delivery(delivery, "UNCERTAIN")
        raise
    if provider_id:
        mark_sent(delivery, provider_id)
        return True
    return False
