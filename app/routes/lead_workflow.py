from flask import Blueprint, abort, jsonify

from app.access import require_role
from app.database import database
from app.lead_assignment import assigned_target, lock_freelancer
from app.lead_changes import lead_workflow, require_revision, save_lead_decision
from app.lead_undo import undo_lead_decision
from app.requests import json_body

lead_workflow_routes = Blueprint("lead_workflow", __name__, url_prefix="/api/leads")


@lead_workflow_routes.get("/workflow")
@require_role("FREELANCER")
def current_workflow():
    return jsonify(lead_workflow())


@lead_workflow_routes.post("/undo")
@require_role("FREELANCER")
def undo_decision():
    body = json_body({"revision"})
    lock_freelancer()
    result = undo_lead_decision(body.get("revision"))
    database.session.commit()
    return jsonify(result)


@lead_workflow_routes.post("/decisions")
@require_role("FREELANCER")
def save_decisions():
    body = json_body({"revision", "changes"})
    changes = body.get("changes")
    if not isinstance(changes, list) or not 1 <= len(changes) <= 1000:
        abort(400, "Eine bis tausend Änderungen gemeinsam speichern")
    identifiers = set()
    for change in changes:
        if (
            not isinstance(change, dict)
            or set(change) - {"target_id", "status", "consent"}
            or type(change.get("target_id")) is not int
            or change["target_id"] in identifiers
            or not isinstance(change.get("status"), str)
            or change.get("status") not in {"EMAIL_APPROVED", "REJECTED", "NOT_SUITABLE", "DEFERRED", "NOT_CALLED"}
        ):
            abort(400, "Jede Änderung benötigt einen eindeutigen Kontakt und eine gültige Entscheidung")
        identifiers.add(change["target_id"])
    lock_freelancer()
    require_revision(body.get("revision"))
    changed = sum(
        save_lead_decision(assigned_target(change["target_id"]), change) for change in sorted(changes, key=lambda value: value["target_id"])
    )
    result = {"changed": changed, "workflow": lead_workflow()}
    database.session.commit()
    return jsonify(result)
