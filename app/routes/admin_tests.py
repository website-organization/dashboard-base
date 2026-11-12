import base64
from io import BytesIO

from flask import Blueprint, abort, g, jsonify, send_file

from app.access import require_role
from app.admin_test_runs import begin_test_run, test_catalog, test_run_record
from app.database import database
from app.models import AuditLog, Job
from app.requests import json_body
from app.unit_history import unit_history

admin_tests = Blueprint("admin_tests", __name__, url_prefix="/api/tests")


@admin_tests.get("")
@require_role("ADMIN")
def catalog():
    return jsonify(test_catalog())


@admin_tests.get("/history")
@require_role("ADMIN")
def history():
    return jsonify(unit_history())


@admin_tests.post("/runs")
@require_role("ADMIN")
def start():
    body = json_body({"request_key", "suite", "test_ids", "confirmed"})
    return jsonify(test_run_record(begin_test_run(body, g.user.id))), 202


@admin_tests.post("/runs/<int:identifier>/cancel")
@require_role("ADMIN")
def cancel(identifier):
    body = json_body({"confirmed"})
    if body.get("confirmed") is not True:
        abort(400, "Testabbruch ausdrücklich bestätigen.")
    job = database.session.get(Job, identifier, with_for_update=True)
    if not job or job.kind != "ADMIN_TEST":
        abort(404)
    if job.status in {"PENDING", "RUNNING"}:
        job.payload = {**job.payload, "cancel_requested": True}
        database.session.add(AuditLog(actor_id=g.user.id, action="ADMIN_TEST_CANCELLED", entity="test:" + str(identifier)))
        database.session.commit()
    return jsonify(test_run_record(job))


@admin_tests.get("/runs/<int:identifier>/images/<int:index>")
@require_role("ADMIN")
def screenshot(identifier, index):
    job = database.session.get(Job, identifier)
    images = job.payload.get("report", {}).get("images", []) if job and job.kind == "ADMIN_TEST" else []
    if not 0 <= index < len(images):
        abort(404)
    return send_file(BytesIO(base64.b64decode(images[index]["content"], validate=True)), mimetype="image/jpeg", etag=False)
