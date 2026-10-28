import hashlib
from datetime import UTC, datetime

from sqlalchemy import select

from app.bank_configuration import banking_configuration
from app.database import database
from app.models import Job
from app.queue import enqueue


def schedule_bank_sync():
    configuration = banking_configuration()
    key = "bank-sync:" + hashlib.sha256(configuration["iban"].encode()).hexdigest()
    job = database.session.scalar(select(Job).where(Job.deduplication_key == key).with_for_update())
    if job is None:
        enqueue("BANK_SYNC", key, {"account": configuration["iban"]})
    elif job.status == "DONE" and job.available_at <= datetime.now(UTC):
        job.status, job.attempts, job.last_error = "PENDING", 0, None
    database.session.commit()
