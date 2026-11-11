import hashlib
import hmac
from datetime import UTC, datetime, timedelta

from flask import current_app
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.admin_preview_settings import preview_settings_version
from app.customer_access import customer_access_allowed
from app.customer_identity import valid_customer_code
from app.database import database
from app.demo_publication import first_demo_publication
from app.models import CustomerSubscription, User
from app.payment_coverage import domain_payment
from app.website_publication import PublicationUnavailable


def demo_window(customer, publication):
    first = customer.demo_first_published_at
    if first is None and publication:
        first = first_demo_publication(customer.slug, publication)
    return first, customer.demo_expires_at or (first + timedelta(days=14) if first else None)


def demo_accessible(customer, publication, now=None):
    if not customer or not publication or not valid_customer_code(customer.access_code):
        return False
    try:
        expires = preview_deadline(customer, publication)
    except PublicationUnavailable:
        return False
    if not expires or not (now or datetime.now(UTC)) < expires:
        return False
    from app.portal_acceptance_state import preview_closed

    return not preview_closed(customer, publication)


def customer_demo_expired(customer):
    expires = preview_deadline(customer, None)
    return bool(expires and datetime.now(UTC) >= expires)


def preview_deadline(customer, publication):
    _, expires = demo_window(customer, publication)
    if domain_payment(customer):
        subscription = database.session.get(CustomerSubscription, customer.id)
        if subscription:
            expires = max(expires or subscription.paid_until, subscription.paid_until)
    return expires


def preview_serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="customer-preview-session-v2")


def preview_session(customer, reviewer_id=None, reviewer_version=None):
    value = {"slug": customer.slug, "identity": preview_identity(customer)}
    if reviewer_id is not None:
        version = preview_settings_version() if reviewer_version is None else reviewer_version
        value.update(reviewer=reviewer_id, reviewer_version=version)
    return preview_serializer().dumps(value)


def preview_identity(customer):
    return hmac.new(current_app.secret_key, b"preview-code:" + customer.access_code.encode(), hashlib.sha256).hexdigest()


def valid_preview_session(customer, token):
    if not isinstance(token, str) or len(token) > 2000:
        return False
    try:
        values = preview_serializer().loads(token, max_age=14 * 24 * 60 * 60)
    except BadSignature:
        return False
    expected = {"slug": customer.slug, "identity": preview_identity(customer)}
    if isinstance(values, dict) and type(values.get("reviewer")) is int:
        try:
            preview_serializer().loads(token, max_age=3600)
        except BadSignature:
            return False
        reviewer = database.session.get(User, values["reviewer"])
        return bool(
            reviewer and reviewer.role == "ADMIN" and values == {**expected, "reviewer": reviewer.id, "reviewer_version": preview_settings_version()}
        )
    return values == expected and customer_access_allowed(customer)


def matches_customer_password(customer, value):
    return valid_customer_code(value) and hmac.compare_digest(value.encode(), customer.access_code.encode()) and customer_access_allowed(customer)
