import hashlib
import json
import re

from flask import abort
from sqlalchemy import select

from app.database import database
from app.models import Customer, PortalRequest, PortalUpload, UpdateRequest
from app.portal_access import updates_available
from app.portal_documents import validate_document_pages
from app.queue import enqueue


def portal_digest(prompt, uploads):
    files = [{key: value[key] for key in ("filename", "content_type", "sha256", "extracted_text")} for value in uploads]
    return hashlib.sha256(json.dumps({"prompt": prompt, "files": files}, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def stored_uploads(record):
    values = database.session.scalars(select(PortalUpload).where(PortalUpload.request_id == record.id).order_by(PortalUpload.id)).all()
    return [{key: getattr(value, key) for key in ("filename", "content_type", "sha256", "content", "extracted_text")} for value in values]


def authorized_portal_update(update, depth=0):
    if update is None or depth > 8:
        raise ValueError("Der Rückfrageverlauf ist zu lang")
    record = database.session.scalar(select(PortalRequest).where(PortalRequest.update_request_id == update.id))
    if record is None or record.customer_id != update.customer_id:
        raise ValueError("Unveränderter Portalauftrag fehlt")
    content = record.prompt
    if record.reply_to_id is not None:
        from app.portal_questions import reply_context

        parent = database.session.get(PortalRequest, record.reply_to_id)
        if parent is None or parent.customer_id != record.customer_id:
            raise ValueError("Die Rückfrage gehört nicht zu diesem Kunden")
        authorized_portal_update(database.session.get(UpdateRequest, parent.update_request_id), depth + 1)
        content, _ = reply_context(database.session.get(Customer, record.customer_id), record.prompt, record.reply_to_id)
    if content != update.content:
        raise ValueError("Der Auftragsinhalt wurde verändert")
    expected = "portal:" + hashlib.sha256((record.customer_id + "\0" + record.request_key).encode()).hexdigest()
    uploads = stored_uploads(record)
    if update.message_id != expected or any(hashlib.sha256(item["content"]).hexdigest() != item["sha256"] for item in uploads):
        raise ValueError("Portalauftrag oder Anhang wurde verändert")
    if record.content_sha256 != portal_digest(content, uploads):
        raise ValueError("Portalauftrag stimmt nicht mit seinem gespeicherten Nachweis überein")
    return record


def submit_portal_update(customer, prompt, key, uploads, reply_to=None):
    from app.portal_questions import reply_context

    customer = database.session.scalar(select(Customer).where(Customer.id == customer.id).with_for_update())
    if reply_to is not None and not prompt and uploads:
        prompt = "Der angeforderte Anhang ist beigefügt."
    if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 12000:
        abort(400, "Bitte beschreiben Sie die gewünschte Änderung mit höchstens 12000 Zeichen.")
    if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{32}", key):
        abort(400, "Der Auftragsschlüssel ist ungültig. Bitte laden Sie die Seite neu.")
    prompt = prompt.strip()
    existing = database.session.scalar(select(PortalRequest).where(PortalRequest.customer_id == customer.id, PortalRequest.request_key == key))
    content, parent = reply_context(customer, prompt, reply_to)
    if parent:
        parent_update = database.session.get(UpdateRequest, parent.update_request_id)
        authorized_portal_update(parent_update)
        if not existing and parent_update.status != "WAITING_REPLY":
            abort(409, "Diese Rückfrage wurde bereits beantwortet.")
        merged = {(entry["sha256"], entry["content_type"]): entry for entry in [*stored_uploads(parent), *uploads]}
        uploads = list(merged.values())
        if len(uploads) > 8 or sum(len(entry["content"]) for entry in uploads) > 32 * 1024 * 1024:
            abort(400, "Der Rückfrageverlauf enthält zu viele Anhänge. Bitte starten Sie eine neue zusammengefasste Änderung.")
    validate_document_pages(uploads)
    digest = portal_digest(content, uploads)
    if existing:
        if existing.content_sha256 != digest or existing.reply_to_id != reply_to:
            abort(409, "Dieser Auftrag wurde bereits mit anderem Inhalt gespeichert.")
        database.session.rollback()
        return existing
    if not updates_available(customer):
        abort(403, "Änderungen sind mit einer aktiven Vorschau oder einem bezahlten laufenden Abonnement möglich.")
    pending = database.session.scalar(
        select(UpdateRequest.id).where(UpdateRequest.customer_id == customer.id, UpdateRequest.status.in_(["PENDING", "BUILDING"]))
    )
    if pending:
        abort(409, "Eine Änderung wird bereits bearbeitet. Bitte warten Sie auf die neue Vorschau.")
    update = UpdateRequest(
        customer_id=customer.id, message_id="portal:" + hashlib.sha256((customer.id + "\0" + key).encode()).hexdigest(), content=content
    )
    database.session.add(update)
    database.session.flush()
    record = PortalRequest(
        customer_id=customer.id, update_request_id=update.id, request_key=key, prompt=prompt, content_sha256=digest, reply_to_id=reply_to
    )
    database.session.add(record)
    database.session.flush()
    for value in uploads:
        database.session.add(PortalUpload(request_id=record.id, **value))
    if parent:
        parent_update.status = "ANSWERED"
    enqueue("UPDATE", "portal-update:" + str(update.id), {"update_request_id": update.id})
    database.session.commit()
    return record
