import re
from datetime import UTC, datetime
from email.errors import HeaderParseError
from email.headerregistry import Address

from flask import abort
from sqlalchemy import select

from app.customer_offer import load_customer, terms, verify_confirmation
from app.database import database
from app.models import AuditLog, CustomerOrder
from app.preview_approval_state import preview_ready
from app.queue import enqueue

billing_fields = {"company_name": 200, "street": 200, "postal_code": 20, "city": 120, "country_code": 2, "email": 254}


def billing_details(value):
    if not isinstance(value, dict) or set(value) != set(billing_fields):
        abort(400, "Vollständige Rechnungsanschrift und E-Mail erforderlich")
    cleaned = {}
    for field, limit in billing_fields.items():
        content = value[field]
        if not isinstance(content, str) or not content.strip() or len(content) > limit or any(ord(character) < 32 for character in content):
            abort(400, "Rechnungsangaben sind unvollständig oder ungültig")
        try:
            content.encode("utf-8")
        except UnicodeError:
            abort(400, "Rechnungsangaben enthalten ungültige Zeichen")
        cleaned[field] = content.strip()
    if not re.fullmatch("[A-Z]{2}", cleaned["country_code"]):
        abort(400, "Ländercode muss aus zwei Großbuchstaben bestehen")
    try:
        address = Address(addr_spec=cleaned["email"])
        if not address.username or not address.domain or address.addr_spec != cleaned["email"]:
            raise ValueError("Ungültige E-Mail")
    except (ValueError, HeaderParseError):
        abort(400, "E-Mail-Adresse ist ungültig")
    return cleaned


def confirm_order(customer_id, body):
    if not isinstance(body, dict) or set(body) != {"confirmation_token", "confirmed", "billing"} or body["confirmed"] is not True:
        abort(400, "Der verbindliche Kauf muss ausdrücklich bestätigt werden")
    signed = verify_confirmation(customer_id, body["confirmation_token"])
    customer = load_customer(customer_id, locked=True)
    existing = database.session.scalar(select(CustomerOrder).where(CustomerOrder.customer_id == customer.id))
    if existing:
        order_id = existing.id
        database.session.rollback()
        return order_id
    if not preview_ready(customer):
        abort(409, "Die aktuelle Vorschau ist noch nicht zur Bestellung freigegeben.")
    configured = terms()
    if not configured:
        abort(503, "Bestellungen sind derzeit nicht verfügbar")
    if signed.get("version") != configured["version"] or signed.get("digest") != configured["digest"]:
        abort(409, "Vertragsbedingungen wurden aktualisiert; bitte die Seite neu öffnen")
    order = CustomerOrder(
        customer_id=customer.id,
        billing=billing_details(body["billing"]),
        terms_version=configured["version"],
        terms_text=configured["text"],
        confirmed_at=datetime.now(UTC),
    )
    database.session.add(order)
    database.session.flush()
    customer.order_confirmed_at, customer.terms_version = order.confirmed_at, order.terms_version
    enqueue("INVOICE", f"invoice:{customer.id}", {"order_id": order.id})
    database.session.add(AuditLog(action="CUSTOMER_ORDER_CONFIRMED", entity=f"order:{order.id}"))
    database.session.commit()
    return order.id
