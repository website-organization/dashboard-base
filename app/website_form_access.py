import hashlib
import hmac
from datetime import UTC, datetime, timedelta

from flask import abort, current_app, g, request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.database import database
from app.demo_access import demo_accessible, valid_preview_session
from app.models import Customer, PortalLoginLimit, WebsiteBuild, WebsiteFormBackend
from app.preview_address import preview_hostname
from app.source_function_access import valid_source_function_authorization
from app.website_form_language import backend_form_language
from app.website_form_working_access import working_form_access
from app.website_publication import PublicationUnavailable, published_website


def form_access(identifier, key, verification=False):
    backend = database.session.get(WebsiteFormBackend, identifier)
    build = database.session.get(WebsiteBuild, identifier) if backend else None
    customer = database.session.get(Customer, build.customer_id) if build else None
    if not customer or not backend.enabled or key not in backend.contracts:
        abort(404)
    hosts = {preview_hostname(customer.slug), customer.slug + ".bievjucs-websites.de"}
    if request.scheme != "https" or request.host not in hosts:
        abort(403)
    g.website_form_language = backend_form_language(backend, build, key)
    if working := working_form_access(customer, backend, verification):
        publication, identity = working
        return backend, customer, publication, identity
    try:
        publication = published_website(customer.slug)
    except PublicationUnavailable:
        abort(403)
    authorization = request.headers.get("Authorization", "")
    if authorization.startswith("Functions "):
        token = authorization.removeprefix("Functions ")
        allowed = request.method in {"GET", "HEAD"} or verification and request.method == "POST"
        if not allowed or not valid_source_function_authorization(customer, publication, token, form_backend=backend):
            abort(401)
        identity = hashlib.sha256(authorization.encode()).hexdigest()
    else:
        if not demo_accessible(customer, publication) or not valid_preview_session(customer, request.cookies.get("website_preview", "")):
            abort(401)
        identity = hashlib.sha256(request.cookies["website_preview"].encode()).hexdigest()
    return backend, customer, publication, identity


def form_rate(identifier, identity, action, maximum):
    value = f"website-form:{identifier}:{identity}:{action}"
    key = hmac.new(current_app.secret_key, value.encode(), hashlib.sha256).hexdigest()
    now = datetime.now(UTC)
    database.session.execute(insert(PortalLoginLimit).values(key=key, window_started_at=now, attempts=0).on_conflict_do_nothing())
    limit = database.session.scalar(select(PortalLoginLimit).where(PortalLoginLimit.key == key).with_for_update())
    if now - limit.window_started_at >= timedelta(minutes=1):
        limit.window_started_at, limit.attempts = now, 0
    if limit.attempts >= maximum:
        database.session.commit()
        abort(429, "Bitte versuchen Sie es in einer Minute erneut.")
    limit.attempts += 1
    database.session.commit()
