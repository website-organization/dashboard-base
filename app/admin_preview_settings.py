import base64
import hmac
import secrets
from datetime import UTC, datetime

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from flask import abort, current_app
from sqlalchemy import select, text

from app.database import database
from app.models import AdminPreviewSettings, AuditLog, User


def preview_settings_version():
    settings = database.session.get(AdminPreviewSettings, 1)
    return settings.version if settings else 0


def preview_password(settings):
    return (
        AESGCM(current_app.config["PREVIEW_PASSWORD_KEY"])
        .decrypt(settings.nonce, settings.ciphertext, ("admin-preview:" + str(settings.version)).encode())
        .decode()
    )


def preview_settings_details():
    settings = database.session.get(AdminPreviewSettings, 1)
    return {
        "password": preview_password(settings) if settings else None,
        "version": settings.version if settings else 0,
        "updated_at": settings.updated_at.isoformat() if settings else None,
    }


def generate_preview_password(body, actor_id):
    actor = database.session.get(User, actor_id)
    if not actor or actor.role != "ADMIN":
        abort(403)
    if set(body) != {"confirmed", "version"} or body["confirmed"] is not True or type(body["version"]) is not int or body["version"] < 0:
        abort(400, "Bestätigte Passwort-Erzeugung mit aktuellem Stand erforderlich.")
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751023)"))
    settings = database.session.scalar(select(AdminPreviewSettings).where(AdminPreviewSettings.id == 1).with_for_update())
    if body["version"] != (settings.version if settings else 0):
        abort(409, "Das Vorschaupasswort wurde zwischenzeitlich geändert. Bitte neu laden.")
    version = (settings.version if settings else 0) + 1
    password = base64.b64encode(secrets.token_bytes(9)).decode()
    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(current_app.config["PREVIEW_PASSWORD_KEY"]).encrypt(nonce, password.encode(), ("admin-preview:" + str(version)).encode())
    if settings is None:
        settings = AdminPreviewSettings(id=1)
        database.session.add(settings)
    settings.version, settings.actor_id, settings.ciphertext, settings.nonce = version, actor.id, ciphertext, nonce
    settings.updated_at = datetime.now(UTC)
    database.session.add(AuditLog(actor_id=actor.id, action="ADMIN_PREVIEW_PASSWORD_GENERATED", entity="admin-preview:" + str(version)))
    database.session.commit()
    return preview_settings_details()


def reviewer_credentials(password):
    settings = database.session.get(AdminPreviewSettings, 1)
    if not settings or not isinstance(password, str) or len(password) != 12:
        return None, None
    actor = database.session.get(User, settings.actor_id)
    valid = actor and actor.role == "ADMIN" and hmac.compare_digest(password.encode(), preview_password(settings).encode())
    return (actor, settings.version) if valid else (None, None)


def password_reviewer(password):
    return reviewer_credentials(password)[0]
