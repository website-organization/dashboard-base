from flask import current_app
from itsdangerous import BadData, URLSafeTimedSerializer

from app.admin_preview_settings import preview_settings_version
from app.customer_access import customer_consent
from app.database import database
from app.demo_access import preview_identity
from app.models import User


def working_serializer(salt="session"):
    return URLSafeTimedSerializer(current_app.secret_key, salt="working-preview-" + salt)


def working_identity(customer, publication, reviewer_id, version):
    return {
        "slug": customer.slug,
        "identity": preview_identity(customer),
        "build_id": publication["build_id"],
        "reviewer": reviewer_id,
        "reviewer_version": version,
    }


def valid_working_session(customer, publication, token):
    if not customer or not publication or not customer_consent(customer) or not isinstance(token, str) or len(token) > 2000:
        return False
    try:
        value = working_serializer().loads(token, max_age=3600)
        user = database.session.get(User, value.get("reviewer")) if type(value.get("reviewer")) is int else None
        version = preview_settings_version()
        return bool(user and user.role == "ADMIN" and value == working_identity(customer, publication, user.id, version))
    except (BadData, TypeError, ValueError, AttributeError):
        return False
