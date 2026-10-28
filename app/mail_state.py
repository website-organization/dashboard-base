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


def mark_sent(delivery, provider_id):
    delivery.provider_message_id = provider_id
    delivery.sent_at = datetime.now(UTC)
    database.session.add(AuditLog(action="MAIL_SENT", entity=str(delivery.id)))
    save_delivery(delivery, "SENT")


def reconcile_sent(client, delivery):
    provider_id = client.sent(delivery.message_id)
    if provider_id:
        if mail_fingerprint(client.message_content(provider_id)) != mail_fingerprint(delivery.content):
            save_delivery(delivery, "UNCERTAIN")
            raise MailDeliveryUncertain("Versandnachweis passt nicht zum gespeicherten Inhalt")
        mark_sent(delivery, provider_id)
        return True
    return False
