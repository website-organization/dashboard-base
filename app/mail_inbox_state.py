import hashlib
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.mail_errors import MailConfigurationError, MailProviderError
from app.models import Mailbox
from app.queue import enqueue


def history_identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,32}", value):
        raise MailProviderError()
    return value


def provider_identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", value):
        raise MailProviderError()
    return value


def mailbox_state(client):
    mailbox = database.session.get(Mailbox, client.email)
    if mailbox:
        return mailbox
    try:
        activated = datetime.fromisoformat(client.credentials["authorized_at"])
        if activated.tzinfo is None or activated > datetime.now(UTC) + timedelta(minutes=5):
            raise ValueError()
        history = history_identifier(client.credentials.get("initial_history_id"))
    except (ValueError, TypeError, KeyError, MailProviderError):
        raise MailConfigurationError("Gmail-Zugang benötigt einen gültigen initialen Postfachstand und Anmeldezeitpunkt") from None
    mailbox = Mailbox(account=client.email, history_id=history, full_sync_history=history, activated_at=activated)
    database.session.add(mailbox)
    check_job_lease(lock=True)
    database.session.commit()
    return mailbox


def queue_received_mail(account, identifier):
    identifier = provider_identifier(identifier)
    key = "gmail-message:" + hashlib.sha256((account + "\0" + identifier).encode()).hexdigest()
    return enqueue("MAIL_RECEIVE", key, {"account": account, "message_id": identifier})


def mailbox_job(account):
    from app.models import Job

    key = "gmail-sync:" + hashlib.sha256(account.encode()).hexdigest()
    return database.session.scalar(select(Job).where(Job.deduplication_key == key).with_for_update()), key
