from datetime import UTC, datetime

from app.database import database
from app.gmail_credentials import gmail_credentials
from app.mail_inbox_state import mailbox_job
from app.mail_message import email_address
from app.queue import enqueue


def schedule_mail_sync():
    account = email_address(gmail_credentials()["email"])
    job, key = mailbox_job(account)
    if job is None:
        enqueue("MAIL_SYNC", key, {"account": account})
    elif job.status == "DONE" and job.available_at <= datetime.now(UTC):
        job.status, job.attempts, job.last_error = "PENDING", 0, None
    database.session.commit()
