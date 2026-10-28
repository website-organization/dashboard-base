import hashlib
import secrets
from datetime import UTC, datetime

from sqlalchemy import select

from app.database import database
from app.mail_context import mail_context
from app.mail_errors import MailContextUnavailable, MailDeliveryUncertain, MailProviderError
from app.mail_message import mail_content, mail_fingerprint
from app.mail_state import save_delivery
from app.models import AuditLog, MailDelivery


def fill_delivery(delivery, payload, customer, client):
    recipient, subject, message, attachment, context = mail_context(payload, customer)
    message_id = "<website-outbox-" + secrets.token_hex(16) + "@bievjucs-websites.de>"
    content = mail_content(client.email, recipient, subject, message, message_id, datetime.now(UTC), attachment)
    if len(content) > 8 * 1024 * 1024:
        raise MailContextUnavailable("E-Mail überschreitet die zulässige Größe")
    delivery.sender, delivery.recipient, delivery.subject = client.email, recipient, subject
    delivery.message_id, delivery.content = message_id, content
    delivery.content_sha256, delivery.context = hashlib.sha256(content).hexdigest(), context
    delivery.provider_draft_id, delivery.attempted_at = None, None


def prepare_delivery(payload, key, customer, client):
    delivery = database.session.scalar(select(MailDelivery).where(MailDelivery.business_key == key))
    if delivery:
        return delivery
    delivery = MailDelivery(business_key=key, customer_id=customer.id, template=payload["template"])
    fill_delivery(delivery, payload, customer, client)
    database.session.add(delivery)
    save_delivery(delivery, "PREPARED")
    return delivery


def prepare_draft(client, delivery):
    expected = mail_fingerprint(delivery.content)
    try:
        matches = client.drafts(delivery.message_id, delivery.content)
    except MailDeliveryUncertain as error:
        save_delivery(delivery, "UNCERTAIN", error)
        raise
    if len(matches) > 1:
        save_delivery(delivery, "UNCERTAIN")
        raise MailDeliveryUncertain("Mehrere passende Gmail-Entwürfe müssen geprüft werden")
    if matches:
        try:
            if mail_fingerprint(client.draft_content(matches[0]["id"])) != expected:
                raise MailContextUnavailable("Gmail-Entwurf wurde verändert")
        except MailContextUnavailable as error:
            save_delivery(delivery, "UNCERTAIN", error)
            raise
        delivery.provider_draft_id = matches[0]["id"]
    else:
        if delivery.status == "UNCERTAIN":
            raise MailDeliveryUncertain("Ergebnis der Entwurfserstellung ist noch ungewiss")
        save_delivery(delivery, "UNCERTAIN")
        try:
            delivery.provider_draft_id = client.create_draft(delivery.content)
        except MailProviderError as error:
            if error.status in {400, 401, 403, 429}:
                save_delivery(delivery, "PREPARED", error)
            raise
    save_delivery(delivery, "PREPARED")


def refresh_delivery(client, delivery, payload, customer):
    mail_context(payload, customer)
    if delivery.provider_draft_id:
        try:
            if mail_fingerprint(client.draft_content(delivery.provider_draft_id)) != mail_fingerprint(delivery.content):
                raise MailContextUnavailable("Geänderter Gmail-Entwurf darf nicht automatisch ersetzt werden")
            client.delete_draft(delivery.provider_draft_id)
        except MailProviderError as error:
            save_delivery(delivery, "UNCERTAIN", error)
            raise MailDeliveryUncertain("Vorhandener Gmail-Entwurf konnte nicht eindeutig entfernt werden") from None
    database.session.add(AuditLog(action="MAIL_REPREPARED", entity=f"mail:{delivery.id}:{delivery.content_sha256}"))
    fill_delivery(delivery, payload, customer, client)
    save_delivery(delivery, "PREPARED")
