from flask import current_app
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.customer_access import customer_consent
from app.demo_access import preview_identity


def serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="preview-health-access-v1")


def health_identity(customer, publication):
    return {"slug": customer.slug, "identity": preview_identity(customer), "commit": publication["commit"], "sequence": publication["sequence"]}


def health_authorization(customer, publication):
    if not customer_consent(customer):
        raise ValueError("Website-Prüfung benötigt eine aktuelle E-Mail-Einwilligung")
    return "Health " + serializer().dumps(health_identity(customer, publication))


def valid_health_authorization(customer, publication, token):
    if not isinstance(token, str) or len(token) > 2000 or not customer_consent(customer):
        return False
    try:
        value = serializer().loads(token, max_age=90)
    except BadSignature:
        return False
    return value == health_identity(customer, publication)
