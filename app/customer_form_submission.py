import hmac
from hashlib import sha256
from unicodedata import category

from flask import abort, current_app

from app.mail_errors import MailContextUnavailable
from app.mail_message import email_address
from app.portal_address import customer_portal_url


def recipient_signature(recipient):
    value = b"customer-form-recipient-v1\x00" + recipient.encode("ascii")
    return hmac.new(current_app.secret_key, value, sha256).hexdigest()


def customer_form_contract(recipient):
    recipient = email_address(recipient)
    return {"recipient": recipient, "action": customer_portal_url("/api/website/contact?key=" + recipient_signature(recipient))}


def field_text(value, maximum, multiline=False):
    if not isinstance(value, str) or len(value) > maximum:
        abort(400, "Ungültiger Formulartext.")
    if any(category(character) in {"Cc", "Cs"} and not (multiline and character in "\r\n\t") for character in value):
        abort(400, "Ungültiges Zeichen im Formulartext.")
    return value.strip()


def parse_customer_form(payload, signature):
    if not isinstance(payload, dict) or set(payload) - {"recipient", "reply_to", "fields"}:
        abort(400, "Ungültige Formularanfrage.")
    try:
        recipient = email_address(payload.get("recipient"))
        reply_to = payload.get("reply_to")
        if reply_to is not None and reply_to != "":
            reply_to = email_address(reply_to)
    except MailContextUnavailable:
        abort(400, "Ungültige E-Mail-Adresse.")
    if not signature.isascii() or not hmac.compare_digest(signature, recipient_signature(recipient)):
        abort(403, "Der Empfänger gehört nicht zu diesem Formular.")
    fields = payload.get("fields")
    if not isinstance(fields, list) or not 1 <= len(fields) <= 64:
        abort(400, "Eine Liste von 1 bis 64 Formularfeldern ist erforderlich.")
    lines = []
    for field in fields:
        if not isinstance(field, dict) or set(field) != {"label", "value"}:
            abort(400, "Jedes Feld benötigt eine Beschriftung und einen Wert.")
        label = field_text(field["label"], 120)
        value = field_text(field["value"], 8000, multiline=True)
        if not label:
            abort(400, "Eine Feldbeschriftung fehlt.")
        if value:
            lines.append(f"{label}: {value}")
    if not lines:
        abort(400, "Mindestens ein Formularfeld muss ausgefüllt sein.")
    return recipient, reply_to or None, "\n\n".join(lines)
