import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from flask import abort, redirect, request, session
from sqlalchemy import delete, select

from app.database import database
from app.demo_access import preview_serializer, valid_preview_session
from app.mobile_browser import MOBILE_PREVIEW_LIMIT, active_mobile_grants
from app.models import Customer, PreviewTicket
from app.portal_address import customer_portal_url
from app.routes.website_access import authorize
from app.working_preview import working_candidate
from app.working_preview_session import valid_working_session, working_serializer


def grant_reviewer(customer, grant):
    cookie = grant["cookie"]
    if grant["kind"] == "working":
        if not valid_working_session(customer, working_candidate(customer), cookie):
            abort(401)
        details = working_serializer().loads(cookie)
    else:
        if not valid_preview_session(customer, cookie):
            abort(401)
        details = preview_serializer().loads(cookie)
    if "reviewer" not in details:
        abort(403)
    return details["reviewer"], details["reviewer_version"]


def mobile_preview_response():
    authorization = authorize()
    if authorization.status_code != 204:
        abort(authorization.status_code)
    customer = database.session.scalar(select(Customer).where(Customer.slug == request.headers["X-Website-Slug"]))
    working = request.cookies.get("working_preview")
    grant = {"kind": "working" if working else "published", "cookie": working or request.cookies.get("website_preview")}
    grant_reviewer(customer, grant)
    token = secrets.token_hex(32)
    now = datetime.now(UTC)
    database.session.execute(delete(PreviewTicket).where(PreviewTicket.expires_at <= now))
    database.session.add(
        PreviewTicket(
            nonce_digest=hashlib.sha256(token.encode()).hexdigest(),
            customer_id=customer.id,
            publication={"purpose": "mobile-view", **grant},
            expires_at=now + timedelta(seconds=60),
        )
    )
    database.session.commit()
    response = redirect(customer_portal_url("/portal/mobile/enter?") + urlencode({"ticket": token}), code=303)
    response.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    return response


def enter_viewer(token):
    if len(token) != 64 or not token.isascii():
        abort(403)
    digest = hashlib.sha256(token.encode()).hexdigest()
    ticket = database.session.scalar(select(PreviewTicket).where(PreviewTicket.nonce_digest == digest).with_for_update())
    if not ticket or ticket.expires_at <= datetime.now(UTC) or ticket.publication.get("purpose") != "mobile-view":
        abort(403)
    customer = database.session.get(Customer, ticket.customer_id)
    grant = {**ticket.publication, "customer": customer.id}
    grant_reviewer(customer, grant)
    grants = dict(session.get("mobile_grants", {}))
    if len(grants) >= MOBILE_PREVIEW_LIMIT:
        active = active_mobile_grants()
        unused = next((key for key in grants if key not in active), None)
        if unused is None:
            abort(429, "Alle acht mobilen Vorschauen sind belegt.")
        del grants[unused]
    database.session.delete(ticket)
    database.session.commit()
    reference = secrets.token_hex(12)
    grants[reference] = grant
    session["mobile_grants"] = grants
    return reference
