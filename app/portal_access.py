import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from flask import abort, current_app, request, session
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.customer_access import customer_access_allowed
from app.database import database
from app.demo_access import customer_demo_expired, matches_customer_password, preview_identity
from app.models import Customer, CustomerOrder, CustomerSubscription, PortalLoginLimit
from app.payment_coverage import domain_payment


def portal_csrf():
    return session.setdefault("portal_csrf", secrets.token_urlsafe(32))


def verify_portal_csrf():
    supplied = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
    expected = session.get("portal_csrf")
    if not isinstance(supplied, str) or not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
        abort(403, "Die Sitzung ist abgelaufen. Bitte laden Sie die Seite neu.")


def portal_customer(locked=False):
    value = session.get("portal_customer")
    if not isinstance(value, dict) or set(value) != {"id", "identity"}:
        abort(401, "Bitte melden Sie sich mit Ihrer Kundenkennung an.")
    query = select(Customer).where(Customer.id == value["id"])
    customer = database.session.scalar(query.with_for_update() if locked else query)
    if customer is None or value["identity"] != preview_identity(customer) or not customer_access_allowed(customer):
        session.pop("portal_customer", None)
        abort(401, "Bitte melden Sie sich erneut an.")
    return customer


def login_customer(code):
    now = datetime.now(UTC)
    address = request.remote_addr or "unknown"
    key = hmac.new(current_app.secret_key, ("portal-login:" + address).encode(), hashlib.sha256).hexdigest()
    database.session.execute(insert(PortalLoginLimit).values(key=key, window_started_at=now, attempts=0).on_conflict_do_nothing())
    limit = database.session.scalar(select(PortalLoginLimit).where(PortalLoginLimit.key == key).with_for_update())
    if now - limit.window_started_at >= timedelta(minutes=15):
        limit.window_started_at, limit.attempts = now, 0
    if limit.attempts >= 10:
        database.session.commit()
        abort(429, "Zu viele Anmeldeversuche. Bitte versuchen Sie es in 15 Minuten erneut.")
    limit.attempts += 1
    customer = database.session.scalar(select(Customer).where(Customer.access_code == code)) if isinstance(code, str) and len(code) == 10 else None
    valid = customer is not None and matches_customer_password(customer, code)
    if valid:
        limit.attempts = 0
    database.session.commit()
    if not valid:
        abort(401, "Die Kundenkennung ist ungültig.")
    session.clear()
    session.update(portal_customer={"id": customer.id, "identity": preview_identity(customer)}, portal_csrf=secrets.token_urlsafe(32))
    session.permanent = True
    return customer


def updates_available(customer):
    ordered = database.session.scalar(select(CustomerOrder.id).where(CustomerOrder.customer_id == customer.id))
    if ordered is None:
        return not customer.demo_retired_at and not customer_demo_expired(customer)
    subscription = database.session.get(CustomerSubscription, customer.id)
    return bool(subscription and subscription.paid_until > datetime.now(UTC) and domain_payment(customer))
