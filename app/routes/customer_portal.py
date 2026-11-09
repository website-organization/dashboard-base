import hashlib
import secrets
from io import BytesIO

from flask import Blueprint, abort, redirect, render_template, request, send_file, session, url_for
from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.database import database
from app.models import PortalRequest, PortalUpload, Target, UpdateRequest
from app.portal_access import login_customer, portal_csrf, portal_customer, updates_available, verify_portal_csrf
from app.portal_updates import submit_portal_update
from app.portal_uploads import uploaded_files

customer_portal = Blueprint("customer_portal", __name__, url_prefix="/portal")


def portal_page(error=None, status=200):
    customer = portal_customer()
    entries = database.session.execute(
        select(PortalRequest, UpdateRequest)
        .join(UpdateRequest)
        .where(PortalRequest.customer_id == customer.id)
        .order_by(PortalRequest.id.desc())
        .limit(50)
    ).all()
    return render_template(
        "portal.html",
        customer=customer,
        target=database.session.get(Target, customer.target_id),
        entries=entries,
        csrf_token=portal_csrf(),
        request_key=secrets.token_hex(16),
        updates_available=updates_available(customer),
        error=error,
    ), status


@customer_portal.get("")
def index():
    if not session.get("portal_customer"):
        return redirect(url_for("customer_portal.login"), code=303)
    return portal_page()


@customer_portal.route("/login", methods=["GET", "POST"])
def login():
    error, status = None, 200
    if request.method == "POST":
        verify_portal_csrf()
        try:
            login_customer(request.form.get("customer_code", "").strip())
        except HTTPException as problem:
            error, status = problem.description, problem.code
        else:
            return redirect(url_for("customer_portal.index"), code=303)
    return render_template("portal-login.html", csrf_token=portal_csrf(), error=error), status


@customer_portal.post("/logout")
def logout():
    verify_portal_csrf()
    session.clear()
    return redirect(url_for("customer_portal.login"), code=303)


@customer_portal.post("/requests")
def submit_request():
    customer = portal_customer()
    verify_portal_csrf()
    try:
        uploads = uploaded_files(request.files.getlist("attachments"))
        submit_portal_update(customer, request.form.get("prompt"), request.form.get("request_key"), uploads)
    except ValueError as error:
        database.session.rollback()
        return portal_page(str(error), 400)
    except HTTPException as error:
        database.session.rollback()
        return portal_page(error.description, error.code)
    return redirect(url_for("customer_portal.index"), code=303)


@customer_portal.get("/uploads/<int:identifier>")
def download_upload(identifier):
    customer = portal_customer()
    if identifier > 2147483647:
        abort(404)
    value = database.session.scalar(
        select(PortalUpload).join(PortalRequest).where(PortalUpload.id == identifier, PortalRequest.customer_id == customer.id)
    )
    if value is None:
        abort(404)
    if hashlib.sha256(value.content).hexdigest() != value.sha256:
        abort(503, "Der Anhang ist momentan nicht verfügbar.")
    return send_file(BytesIO(value.content), mimetype=value.content_type, as_attachment=True, download_name=value.filename, etag=False)


@customer_portal.after_request
def protect(response):
    response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response
