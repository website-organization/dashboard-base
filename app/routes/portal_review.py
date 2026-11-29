import secrets
from urllib.parse import urlencode

from flask import Blueprint, abort, redirect, render_template, request, session, url_for
from werkzeug.exceptions import HTTPException

from app.admin_review_handoff import consume_admin_review_entry
from app.build_progress import BuildAlreadyRunning
from app.database import database
from app.demo_preparation import change_review_demo, preparation_details, start_review_build
from app.models import Target
from app.portal_access import portal_csrf, verify_portal_csrf
from app.portal_address import administration_url
from app.portal_review_access import login_reviewer, require_reviewer, review_customer, reviewer
from app.preview_address import preview_url
from app.preview_approval import approve_preview
from app.preview_approval_state import review_context
from app.preview_handoff import issue_ticket
from app.preview_requirements import manual_checks
from app.website_health import HealthAlreadyRunning
from app.website_publication import PublicationUnavailable
from app.working_preview_ticket import issue_working_ticket

portal_review = Blueprint("portal_review", __name__, url_prefix="/portal/review")


def review_page(code, error=None, status=200):
    if reviewer() is None:
        return render_template("portal-review-login.html", code=code, csrf_token=portal_csrf(), error=error), status
    customer = review_customer(code)
    try:
        state = review_context(customer.slug)[0]
    except PublicationUnavailable:
        state = {"can_approve": False, "status": "UNAVAILABLE", "reason": "Die Vorschau wird noch vorbereitet."}
    return render_template(
        "portal-review.html",
        customer=customer,
        target=database.session.get(Target, customer.target_id),
        state=state,
        preparation=preparation_details(customer),
        request_key=secrets.token_hex(16),
        csrf_token=portal_csrf(),
        administration_url=administration_url(),
        error=error,
    ), status


@portal_review.get("/<code>")
def show(code):
    return review_page(code)


@portal_review.get("/<code>/admin-entry")
def admin_entry(code):
    consume_admin_review_entry(review_customer(code), request.args.get("ticket"))
    response = redirect(url_for("portal_review.show", code=code), code=303)
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@portal_review.post("/<code>/login")
def login(code):
    verify_portal_csrf()
    try:
        login_reviewer(request.form.get("password", ""))
    except HTTPException as error:
        return review_page(code, error.description, error.code)
    return redirect(url_for("portal_review.show", code=code), code=303)


@portal_review.post("/<code>/build")
@portal_review.post("/<code>/changes")
def prepare(code):
    user = require_reviewer()
    verify_portal_csrf()
    customer = review_customer(code)
    try:
        expected = int(request.form.get("build_id", ""))
        if request.path.endswith("/build"):
            start_review_build(customer, user.id, expected)
        else:
            change_review_demo(customer, user.id, expected, request.form.get("prompt"), request.form.get("request_key"))
    except (ValueError, HTTPException) as error:
        database.session.rollback()
        status = error.code if isinstance(error, HTTPException) else 400
        message = error.description if isinstance(error, HTTPException) else "Bitte den aktuellen Auftrag erneut laden."
        return review_page(code, message, status)
    return redirect(url_for("portal_review.show", code=code), code=303)


@portal_review.get("/<code>/preview")
def preview(code):
    user = require_reviewer()
    customer = review_customer(code)
    working = request.args.get("working") == "1"
    issue = issue_working_ticket if working else issue_ticket
    ticket = issue(customer, user.id, session["portal_reviewer_version"])
    parameters = {"ticket": ticket, **({"working": "1"} if working else {})}
    return redirect(preview_url(customer.slug) + "/__preview/enter?" + urlencode(parameters), code=303)


@portal_review.post("/<code>/approve")
def approve(code):
    user = require_reviewer()
    verify_portal_csrf()
    customer = review_customer(code)
    try:
        try:
            build_id, sequence = int(request.form.get("build_id", "")), int(request.form.get("sequence", ""))
        except ValueError:
            abort(400, "Bitte die aktuelle Vorschau erneut laden.")
        body = {
            "build_id": build_id,
            "sequence": sequence,
            "commit": request.form.get("commit"),
            "confirmed": request.form.get("confirmed") == "yes",
            "checks": {name: request.form.get(name) == "yes" for name in manual_checks},
        }
        approve_preview(customer.slug, body, user.id)
    except HTTPException as error:
        database.session.rollback()
        return review_page(code, error.description, error.code)
    except (BuildAlreadyRunning, HealthAlreadyRunning, PublicationUnavailable):
        database.session.rollback()
        return review_page(code, "Der Vorschau-Stand wird gerade aktualisiert. Bitte erneut prüfen.", 409)
    return redirect(url_for("portal_review.show", code=code), code=303)


@portal_review.after_request
def protect(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'self'; img-src 'self'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    )
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response
