import re

from flask import Blueprint, abort, jsonify

from app.access import require_role
from app.job_planning_plans import scope_plan
from app.job_report_storage import delete_job_reports, report_deleted
from app.routes.jobs import detail_context

job_planning = Blueprint("job_planning", __name__, url_prefix="/api")


@job_planning.get("/jobs/<int:job_id>/rounds/<int:round_number>/planning/<scope_id>")
@require_role("ADMIN")
def job_scope_plan(job_id, round_number, scope_id):
    return scope_response(job_id, round_number, scope_id)


@job_planning.get("/jobs/<int:job_id>/rounds/<int:round_number>/test-planning/<scope_id>")
@require_role("ADMIN")
def job_test_scope_plan(job_id, round_number, scope_id):
    return scope_response(job_id, round_number, scope_id, test=True)


def scope_response(job_id, round_number, scope_id, test=False):
    if not 1 <= round_number <= 2147483647 or not re.fullmatch(r"global|0|[1-9][0-9]{0,9}", scope_id):
        abort(400, "Ungültiger Planungsbereich")
    row = detail_context(job_id)[0]
    if report_deleted(row):
        abort(410, "Die ausführlichen Planinhalte dieses Auftrags wurden gelöscht.")
    build = row[4]
    if build is None:
        abort(404, "Website-Planung fehlt")
    content = scope_plan(build, build.review or {}, round_number, scope_id, test=test)
    if content is None:
        abort(404, "Für diesen Bereich ist kein Planinhalt überliefert.")
    return jsonify(content=content)


@job_planning.delete("/jobs/<int:job_id>/planning-reports")
@require_role("ADMIN")
def delete_planning_reports(job_id):
    row, _, identifiers = detail_context(job_id)
    delete_job_reports(row, identifiers)
    return jsonify(status="ok")
