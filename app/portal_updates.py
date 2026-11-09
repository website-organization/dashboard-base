import hashlib
import json
import re

from flask import abort
from sqlalchemy import select

from app.database import database
from app.models import Customer, PortalRequest, PortalUpload, UpdateRequest
from app.portal_access import updates_available
from app.queue import enqueue


def portal_digest(prompt, uploads):
    files = [{key: value[key] for key in ("filename", "content_type", "sha256", "extracted_text")} for value in uploads]
    return hashlib.sha256(json.dumps({"prompt": prompt, "files": files}, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def stored_uploads(record):
    values = database.session.scalars(select(PortalUpload).where(PortalUpload.request_id == record.id).order_by(PortalUpload.id)).all()
    return [{key: getattr(value, key) for key in ("filename", "content_type", "sha256", "content", "extracted_text")} for value in values]


def authorized_portal_update(update):
    record = database.session.scalar(select(PortalRequest).where(PortalRequest.update_request_id == update.id))
    if record is None or record.customer_id != update.customer_id or record.prompt != update.content:
        raise ValueError("Unveränderter Portalauftrag fehlt")
    expected = "portal:" + hashlib.sha256((record.customer_id + "\0" + record.request_key).encode()).hexdigest()
    uploads = stored_uploads(record)
    if update.message_id != expected or any(hashlib.sha256(item["content"]).hexdigest() != item["sha256"] for item in uploads):
        raise ValueError("Portalauftrag oder Anhang wurde verändert")
    if record.content_sha256 != portal_digest(record.prompt, uploads):
        raise ValueError("Portalauftrag stimmt nicht mit seinem gespeicherten Nachweis überein")
    return record


def submit_portal_update(customer, prompt, key, uploads):
    customer = database.session.scalar(select(Customer).where(Customer.id == customer.id).with_for_update())
    if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 12000:
        abort(400, "Bitte beschreiben Sie die gewünschte Änderung mit höchstens 12000 Zeichen.")
    if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{32}", key):
        abort(400, "Der Auftragsschlüssel ist ungültig. Bitte laden Sie die Seite neu.")
    prompt = prompt.strip()
    digest = portal_digest(prompt, uploads)
    existing = database.session.scalar(select(PortalRequest).where(PortalRequest.customer_id == customer.id, PortalRequest.request_key == key))
    if existing:
        if existing.content_sha256 != digest:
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
        customer_id=customer.id, message_id="portal:" + hashlib.sha256((customer.id + "\0" + key).encode()).hexdigest(), content=prompt
    )
    database.session.add(update)
    database.session.flush()
    record = PortalRequest(customer_id=customer.id, update_request_id=update.id, request_key=key, prompt=prompt, content_sha256=digest)
    database.session.add(record)
    database.session.flush()
    for value in uploads:
        database.session.add(PortalUpload(request_id=record.id, **value))
    enqueue("UPDATE", "portal-update:" + str(update.id), {"update_request_id": update.id})
    database.session.commit()
    return record
