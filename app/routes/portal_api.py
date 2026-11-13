from flask import Blueprint, abort, jsonify, redirect, request, url_for

from app.build_progress import BuildAlreadyRunning
from app.database import database
from app.job_deferred import JobDeferred
from app.models import UpdateRequest
from app.portal_acceptance import accept_preview
from app.portal_access import portal_customer, verify_portal_csrf
from app.portal_state import customer_state
from app.portal_submission import submit_from_form
from app.preview_undo import undo_preview

portal_api = Blueprint("portal_api", __name__, url_prefix="/portal")


@portal_api.get("/state")
def state():
    return jsonify(customer_state(portal_customer()))


@portal_api.post("/updates")
def create_update():
    try:
        record = submit_from_form()
    except ValueError as error:
        abort(400, str(error))
    update = database.session.get(UpdateRequest, record.update_request_id)
    return jsonify(id=record.id, status=update.status), 202


@portal_api.post("/accept")
def accept_candidate():
    customer = portal_customer()
    verify_portal_csrf()
    try:
        record = accept_preview(customer, request.form.get("confirmation_token"), request.form.get("confirmed") == "true")
    except BuildAlreadyRunning:
        abort(409, "Die Vorschau wird bereits bearbeitet. Bitte laden Sie den aktuellen Stand neu.")
    if request.accept_mimetypes.best == "text/html":
        return redirect(url_for("customer_pages.show", customer_id=customer.access_code), code=303)
    return jsonify(id=record.id, accepted_at=record.accepted_at.isoformat())


@portal_api.post("/undo")
def undo_candidate():
    customer = portal_customer()
    verify_portal_csrf()
    try:
        record = undo_preview(customer, request.form.get("confirmation_token"), request.form.get("confirmed") == "true")
    except (BuildAlreadyRunning, JobDeferred):
        abort(409, "Die Demo wird bereits bearbeitet. Bitte versuchen Sie es gleich erneut.")
    update = database.session.get(UpdateRequest, record.update_request_id)
    return jsonify(id=record.id, status=update.status), 202
