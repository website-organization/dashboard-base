from datetime import UTC, datetime

from sqlalchemy import select

from app.database import database
from app.models import Job
from app.queue import enqueue


def queue_preview_mail(customer):
    key = "preview-mail:" + customer.id
    job = database.session.scalar(select(Job).where(Job.deduplication_key == key).with_for_update())
    if job and (job.status == "FAILED" or job.status == "CANCELLED" and job.last_error == "LEAD_DECISION_REVOKED"):
        job.status, job.attempts, job.last_error = "PENDING", 0, None
        job.lease_until, job.lease_token = None, None
        job.available_at = datetime.now(UTC)
    else:
        enqueue("MAIL", key, {"template": "PREVIEW", "customer_id": customer.id})
