import hashlib
import hmac
import re
import time

from flask import Blueprint, abort, current_app, g, jsonify, redirect, render_template, request, session, url_for
from flask_sock import Sock

from app.database import database
from app.demo_access import demo_accessible
from app.local_preview_configuration import local_preview_enabled
from app.mobile_browser import current_browser, start_browser, valid_input
from app.mobile_frames import http_frames, socket_frames
from app.mobile_handoff import enter_viewer, grant_reviewer
from app.mobile_target import original_website_url, website_destination
from app.models import Customer, Target
from app.portal_access import portal_csrf, verify_portal_csrf
from app.portal_address import customer_portal_url
from app.portal_review_access import require_reviewer, review_customer
from app.preview_address import preview_url
from app.website_publication import PublicationUnavailable, published_website
from app.working_preview import working_candidate

mobile_viewer = Blueprint("mobile_viewer", __name__, url_prefix="/portal/mobile")
frame_route = "/<scope>/<kind>/frames/<tab>/<generation>"


@mobile_viewer.before_request
def portal_origin():
    if request.host_url != customer_portal_url("/"):
        abort(403)
    if request.endpoint == "mobile_viewer.socket_frames":
        if request.headers.get("Origin") != request.host_url.rstrip("/"):
            abort(403)
        g.frame_browser = authorized_browser(**request.view_args)


def access(scope, kind):
    if kind not in {"original", "working", "published"}:
        abort(404)
    category, _, reference = scope.partition("-")
    if category == "review":
        reviewer = require_reviewer()
        return review_customer(reference), reviewer.id, session["portal_reviewer_version"]
    grant = session.get("mobile_grants", {}).get(reference) if category == "grant" else None
    if not grant or grant["kind"] != kind:
        abort(403)
    customer = database.session.get(Customer, grant["customer"])
    if not customer:
        abort(403)
    return customer, *grant_reviewer(customer, grant)


@mobile_viewer.get("/enter")
def enter():
    reference = enter_viewer(request.args.get("ticket", ""))
    location = url_for("mobile_viewer.show", scope="grant-" + reference, kind=session["mobile_grants"][reference]["kind"])
    return redirect(location, code=303)


@mobile_viewer.get("/<scope>/<kind>")
def show(scope, kind):
    access(scope, kind)
    return render_template("preview-mobile.html", scope=scope, kind=kind, csrf_token=portal_csrf())


def session_identity(scope, kind, tab):
    if not re.fullmatch(r"[a-f0-9]{32}", tab):
        abort(400)
    customer, reviewer, version = access(scope, kind)
    identity = f"{portal_csrf()}:{customer.id}:{scope}:{kind}:{reviewer}:{version}:{tab}".encode()
    owner = hmac.new(current_app.secret_key, identity, hashlib.sha256).hexdigest()
    if kind == "original" and not original_website_url(database.session.get(Target, customer.target_id)):
        abort(404)
    if kind == "working" and not working_candidate(customer):
        abort(403)
    if kind == "published":
        try:
            allowed = demo_accessible(customer, published_website(customer.slug))
        except PublicationUnavailable:
            allowed = False
        if not allowed:
            abort(403)
    return owner, customer, reviewer, version


@mobile_viewer.post("/session")
def update():
    verify_portal_csrf()
    if request.content_length is None or request.content_length > 16384:
        abort(413)
    body = request.get_json()
    if not isinstance(body, dict) or not all(isinstance(body.get(key), str) for key in ("tab", "scope", "kind", "action")):
        abort(400)
    tab, scope, kind, action = (body[key] for key in ("tab", "scope", "kind", "action"))
    owner, customer, reviewer, version = session_identity(scope, kind, tab)
    if not local_preview_enabled():
        abort(503, "Die Chromium-Geräteemulation ist lokal verfügbar.")
    if action == "open":
        generation = body.get("generation")
        if generation is not None and (not isinstance(generation, str) or not re.fullmatch(r"[a-f0-9]{32}", generation)):
            abort(400)
        grant = scope.removeprefix("grant-") if scope.startswith("grant-") else None
        preview = None if kind == "original" else preview_url(customer.slug)
        generation = start_browser(owner, lambda: website_destination(customer, kind, reviewer, version), preview, grant, generation)
        stream = url_for("mobile_viewer.frames", scope=scope, kind=kind, tab=tab, generation=generation)
        return jsonify(generation=generation, stream=stream)
    browser = current_browser(owner, body.get("generation"), release=action == "release")
    if action == "release":
        browser.close()
    elif action == "input":
        events = body.get("events")
        if not isinstance(events, list) or not 1 <= len(events) <= 64 or not all(valid_input(e) for e in events):
            abort(400)
        try:
            browser.send(events)
        except (OSError, ValueError):
            abort(410, "Die Verbindung zum mobilen Browser wurde beendet.")
        browser.activity = time.monotonic()
    elif action != "heartbeat":
        abort(400)
    browser.lease = time.monotonic()
    return jsonify({})


def authorized_browser(scope, kind, tab, generation):
    return current_browser(session_identity(scope, kind, tab)[0], generation)


@mobile_viewer.get(frame_route)
def frames(scope, kind, tab, generation):
    return http_frames(authorized_browser(scope, kind, tab, generation))


Sock().route(frame_route, bp=mobile_viewer)(socket_frames)


@mobile_viewer.after_request
def protect(response):
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "X-Robots-Tag": "noindex, nofollow",
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' blob:; "
            "base-uri 'none'; frame-ancestors 'none'",
        }
    )
    return response
