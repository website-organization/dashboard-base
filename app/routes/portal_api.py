from flask import Blueprint, abort, jsonify

from app.database import database
from app.models import UpdateRequest
from app.portal_access import portal_customer
from app.portal_state import customer_state
from app.portal_submission import submit_from_form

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
