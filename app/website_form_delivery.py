import hashlib
from datetime import UTC, datetime

from app.build_progress import check_job_lease
from app.database import database
from app.gmail_client import GmailClient
from app.mail_delivery import mail_lock
from app.mail_errors import MailContextUnavailable, MailDeliveryUncertain, MailProviderError
from app.mail_message import email_address, mail_content, mail_fingerprint
from app.mail_prepare import prepare_draft
from app.mail_state import mark_sent, reconcile_sent, save_delivery
from app.models import WebsiteFormBackend, WebsiteFormMessage


def dispatch_form_message(client, delivery, backend):
    if not backend.enabled or delivery.recipient != backend.preview_recipient:
        raise MailContextUnavailable("Vorschauempfänger wurde geändert oder das Formular deaktiviert")
    if delivery.status == "QUEUED":
        delivery.sender = client.email
        delivery.subject = f"[Vorschautest] Kontaktformular {delivery.backend_id}"
        delivery.message_id = f"<website-form-{delivery.nonce}@bievjucs-websites.de>"
        body = "Kontaktformular-Vorschautest\n\n" + "\n\n".join(name + ": " + value for name, value in sorted(delivery.fields.items()))
        delivery.content = mail_content(
            client.email, email_address(backend.preview_recipient), delivery.subject, body, delivery.message_id, datetime.now(UTC)
        )
        delivery.content_sha256 = hashlib.sha256(delivery.content).hexdigest()
        save_delivery(delivery, "PREPARED")
    if client.email != delivery.sender or hashlib.sha256(delivery.content).hexdigest() != delivery.content_sha256:
        raise MailContextUnavailable("Gespeicherter Formularversand wurde geändert")
    if reconcile_sent(client, delivery):
        return
    if delivery.status == "UNCERTAIN" and delivery.attempted_at is None and not delivery.provider_draft_id:
        prepare_draft(client, delivery)
    if delivery.status in {"SENDING", "UNCERTAIN"}:
        raise MailDeliveryUncertain("Formularversand muss vor einem erneuten Versuch geklärt werden")
    if not delivery.provider_draft_id:
        prepare_draft(client, delivery)
    if mail_fingerprint(client.draft_content(delivery.provider_draft_id)) != mail_fingerprint(delivery.content):
        raise MailContextUnavailable("Gmail-Formularentwurf wurde geändert")
    database.session.refresh(backend)
    if not backend.enabled or delivery.recipient != backend.preview_recipient:
        raise MailContextUnavailable("Formularfreigabe wurde während des Versands geändert")
    check_job_lease()
    delivery.attempted_at = datetime.now(UTC)
    save_delivery(delivery, "SENDING")
    try:
        result = client.send_draft(delivery.provider_draft_id)
        if not isinstance(result.get("id"), str) or not result["id"]:
            raise MailProviderError()
    except MailProviderError as error:
        save_delivery(delivery, "PREPARED" if error.status in {400, 401, 403, 429} else "UNCERTAIN", error)
        raise
    mark_sent(delivery, result["id"])


def deliver_form_message(payload):
    if not isinstance(payload, dict) or set(payload) != {"message_id"} or type(payload["message_id"]) is not int:
        raise MailContextUnavailable("Eindeutiger Formularversandauftrag erforderlich")
    delivery = database.session.get(WebsiteFormMessage, payload["message_id"])
    if not delivery:
        raise MailContextUnavailable("Gespeicherte Formularnachricht fehlt")
    with mail_lock("website-form:" + delivery.nonce):
        database.session.refresh(delivery)
        if delivery.status == "SENT":
            return
        backend = database.session.get(WebsiteFormBackend, delivery.backend_id)
        try:
            dispatch_form_message(GmailClient(), delivery, backend)
        except Exception as error:
            database.session.rollback()
            check_job_lease(lock=True)
            delivery.last_error = type(error).__name__
            database.session.commit()
            raise
