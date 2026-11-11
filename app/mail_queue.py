from sqlalchemy import select

from app.database import database
from app.job_history import requeue_job
from app.models import Job
from app.queue import enqueue


def queue_preview_mail(customer):
    key = "preview-mail:" + customer.id
    job = database.session.scalar(select(Job).where(Job.deduplication_key == key).with_for_update())
    if job and (job.status == "FAILED" or job.status == "CANCELLED" and job.last_error == "LEAD_DECISION_REVOKED"):
        requeue_job(job)
    else:
        enqueue("MAIL", key, {"template": "PREVIEW", "customer_id": customer.id})
