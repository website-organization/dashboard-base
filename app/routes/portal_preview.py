from urllib.parse import urlencode

from flask import Blueprint, abort, redirect, request, session, url_for

from app.demo_access import preview_session
from app.portal_access import portal_customer
from app.preview_address import preview_hostname, preview_url
from app.preview_handoff import consume_ticket, issue_ticket
from app.working_preview_ticket import consume_working_ticket

portal_preview = Blueprint("portal_preview", __name__)


@portal_preview.get("/portal/preview")
def launch():
    if not session.get("portal_customer"):
        return redirect(url_for("customer_portal.login"), code=303)
    customer = portal_customer()
    ticket = issue_ticket(customer)
    return redirect(preview_url(customer.slug) + "/__preview/enter?" + urlencode({"ticket": ticket}), code=303)


@portal_preview.get("/preview/enter")
def enter():
    slug = request.headers.get("X-Website-Slug", "")
    try:
        host = preview_hostname(slug)
    except ValueError:
        abort(404)
    if request.scheme != "https" or request.host != host:
        abort(403)
    if request.args.get("working") == "1":
        cookie = consume_working_ticket(slug, request.args.get("ticket"))
        response = redirect("/", code=303)
        response.set_cookie("working_preview", cookie, max_age=3600, secure=True, httponly=True, samesite="Lax")
        return response
    customer, reviewer_id, reviewer_version = consume_ticket(slug, request.args.get("ticket"))
    response = redirect("/", code=303)
    response.delete_cookie("working_preview", secure=True, httponly=True, samesite="Lax")
    response.set_cookie(
        "website_preview",
        preview_session(customer, reviewer_id, reviewer_version),
        max_age=3600 if reviewer_id else 14 * 86400,
        secure=True,
        httponly=True,
        samesite="Strict",
    )
    return response
