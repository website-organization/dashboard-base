import re
from datetime import UTC, datetime
from decimal import Decimal

from flask import abort

from app.database import database
from app.models import AuditLog
from app.offer_terms import offer_settings, price_fields, settings_values, terms, text_fields


def settings_details():
    settings = offer_settings()
    if settings is None:
        abort(503, "Angebotseinstellungen sind noch nicht eingerichtet")
    configured = terms()
    return {
        **settings_values(settings),
        "version": settings.version,
        "updated_at": settings.updated_at.isoformat(),
        "terms_version": configured["version"] if configured else None,
        "terms_text": configured["text"] if configured else "",
        "invoice_amount": configured["invoice_amount"] if configured else None,
        "tax_included": configured["tax_included"] if configured else None,
        "tax_rate": configured["tax_rate"] if configured else None,
    }


def update_settings(body, actor_id):
    if not isinstance(body, dict) or set(body) != {"version", *price_fields, *text_fields}:
        abort(400, "Vollständige Angebotseinstellungen erforderlich")
    if type(body["version"]) is not int or body["version"] < 1:
        abort(400, "Gültige Einstellungsfassung erforderlich")
    cleaned = {}
    for field in price_fields:
        value = body[field]
        if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,6})(?:\.[0-9]{1,2})?", value):
            abort(400, "Preise müssen positive Dezimalbeträge mit höchstens zwei Nachkommastellen sein")
        cleaned[field] = Decimal(value)
    if cleaned["setup_amount"] + cleaned["annual_amount"] <= 0:
        abort(400, "Der Gesamtpreis muss größer als null sein")
    for field in text_fields:
        value = body[field]
        if not isinstance(value, str) or not value.strip() or len(value) > 4000:
            abort(400, "Alle Vertragsfelder müssen ausgefüllt sein und dürfen höchstens 4000 Zeichen enthalten")
        value = value.replace("\r\n", "\n")
        if any(ord(character) == 127 or ord(character) < 32 and character != "\n" for character in value):
            abort(400, "Vertragsfelder enthalten unzulässige Steuerzeichen")
        try:
            value.encode("utf-8")
        except UnicodeError:
            abort(400, "Vertragsfelder enthalten ungültige Zeichen")
        cleaned[field] = value.strip()
    settings = offer_settings(locked=True)
    if settings is None:
        abort(503, "Angebotseinstellungen sind noch nicht eingerichtet")
    if body["version"] != settings.version:
        abort(409, "Einstellungen wurden zwischenzeitlich geändert. Bitte neu laden und Änderungen erneut prüfen.")
    if any(getattr(settings, field) != value for field, value in cleaned.items()):
        for field, value in cleaned.items():
            setattr(settings, field, value)
        settings.version += 1
        settings.updated_at = datetime.now(UTC)
        database.session.add(AuditLog(actor_id=actor_id, action="OFFER_SETTINGS_UPDATED", entity=f"offer-settings:{settings.version}"))
    database.session.commit()
    return settings_details()
