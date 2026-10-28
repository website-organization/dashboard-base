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
