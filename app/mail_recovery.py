import hashlib
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import quote, urlencode

from flask import abort, g
from sqlalchemy import select

from app.database import database
from app.gmail_client import GmailClient
from app.mail_context import mail_context, mail_identity
from app.mail_delivery import mail_lock
from app.mail_errors import MailContextUnavailable, MailDeliveryUncertain, MailProviderError
from app.mail_message import mail_fingerprint, outbox_marker
from app.mail_recovery_state import delivery_payload, finish_recovery, recovery_jobs, recovery_serializer, recovery_snapshot, verify_recovery_token
from app.mail_state import assign_sent, sent_message
from app.models import AuditLog, MailDelivery


def inspect_delivery(client, delivery):
    if client.email != delivery.sender or hashlib.sha256(delivery.content).hexdigest() != delivery.content_sha256:
        return "CHANGED"
    try:
        provider_id = sent_message(client, delivery)
    except (MailDeliveryUncertain, MailContextUnavailable):
        return "CHANGED"
    if provider_id:
        assign_sent(delivery, provider_id)
        return "SENT"
    if not delivery.provider_draft_id and delivery.attempted_at is None:
        try:
            matches = client.drafts(delivery.message_id, delivery.content)
            if len(matches) > 1:
                return "CHANGED"
            if matches:
                if mail_fingerprint(client.draft_content(matches[0]["id"])) != mail_fingerprint(delivery.content):
                    return "CHANGED"
                delivery.provider_draft_id = matches[0]["id"]
        except (MailContextUnavailable, MailDeliveryUncertain):
            return "CHANGED"
    if not delivery.provider_draft_id:
        return "MISSING"
    try:
        if mail_fingerprint(client.draft_content(delivery.provider_draft_id)) != mail_fingerprint(delivery.content):
            return "CHANGED"
    except MailContextUnavailable:
        return "CHANGED"
    except MailProviderError as error:
        if error.status == 404:
            return "MISSING"
        raise
    try:
        payload = delivery_payload(delivery)
        _, customer = mail_identity(payload)
        if mail_context(payload, customer)[4] != delivery.context:
            return "CONTEXT_CHANGED"
    except MailContextUnavailable:
        return "CONTEXT_CHANGED"
    return "DRAFT"


def recovery_record(delivery, state):
    available = state == "DRAFT"
    now = datetime.now(UTC)
    address = "https://mail.google.com/mail/?" + urlencode({"authuser": delivery.sender})
    query = "rfc822msgid:" + delivery.message_id
    if outbox_marker(delivery.content):
        query = "to:" + json.dumps(delivery.recipient) + " after:" + str(max(0, int(delivery.created_at.timestamp()) - 600))
    return {
        "delivery_id": delivery.id,
        "state": state,
        "can_resume": available,
        "sender": delivery.sender,
        "recipient": delivery.recipient,
        "message_id": delivery.message_id,
        "gmail_url": address + "#search/" + quote(query, safe=""),
        "checked_at": now.isoformat(),
        "expires_at": (now + timedelta(minutes=5)).isoformat() if available else None,
        "resume_token": recovery_serializer().dumps(recovery_snapshot(delivery)) if available else None,
    }


def recover_delivery(identifier, token=None):
    delivery = database.session.get(MailDelivery, identifier)
    if delivery is None:
        abort(404, "Mail fehlt")
    with mail_lock(delivery.business_key):
        delivery = database.session.scalar(select(MailDelivery).where(MailDelivery.id == identifier).execution_options(populate_existing=True))
        jobs = recovery_jobs(delivery)
        if delivery.status == "SENT":
            finish_recovery(jobs, "DONE", delivery)
            database.session.commit()
            return recovery_record(delivery, "SENT")
        if delivery.status not in {"SENDING", "UNCERTAIN"}:
            abort(409, "Nur ungewisse Versandfälle abgleichen")
        if token is not None:
            verify_recovery_token(delivery, token)
        state = inspect_delivery(GmailClient(), delivery)
        if state == "DRAFT" and not jobs:
            abort(409, "Zugehöriger Versandauftrag fehlt")
        if state == "SENT":
            finish_recovery(jobs, "DONE", delivery)
        elif token is not None:
            if state != "DRAFT":
                abort(409, "Aktueller Versandzustand erlaubt keine Wiederaufnahme")
            delivery.status, delivery.last_error = "PREPARED", None
            finish_recovery(jobs, "PENDING", delivery)
        else:
            delivery.status = "UNCERTAIN"
            database.session.add(AuditLog(actor_id=g.user.id, action="MAIL_CHECKED", entity=str(delivery.id)))
        database.session.commit()
        return recovery_record(delivery, "RESUMED" if token is not None and state == "DRAFT" else state)
