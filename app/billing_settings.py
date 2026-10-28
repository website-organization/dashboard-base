from datetime import UTC, datetime

from flask import abort
from sqlalchemy import select

from app.billing_settings_validation import missing_fields, validate_profile
from app.database import database
from app.models import AuditLog, BillingSettings


def billing_settings(locked=False):
    query = select(BillingSettings).where(BillingSettings.id == 1)
    settings = database.session.scalar(query.with_for_update() if locked else query)
    if settings is None:
        abort(503, "Rechnungsstellereinstellungen sind noch nicht eingerichtet")
    return settings


def billing_settings_details():
    settings = billing_settings()
    missing = missing_fields(settings.profile)
    return {
        **settings.profile,
        "version": settings.version,
        "updated_at": settings.updated_at.isoformat(),
        "ready": not missing,
        "missing_fields": missing,
    }


def update_billing_settings(body, actor_id):
    profile = validate_profile(body)
    settings = billing_settings(locked=True)
    if body["version"] != settings.version:
        abort(409, "Rechnungssteller wurde zwischenzeitlich geändert. Bitte neu laden und Änderungen erneut prüfen.")
    if settings.profile != profile:
        settings.profile = profile
        settings.version += 1
        settings.updated_at = datetime.now(UTC)
        database.session.add(AuditLog(actor_id=actor_id, action="BILLING_SETTINGS_UPDATED", entity=f"billing-settings:{settings.version}"))
    database.session.commit()
    return billing_settings_details()
