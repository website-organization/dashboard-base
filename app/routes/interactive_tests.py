import json
import re
from io import BytesIO

from flask import Blueprint, abort, g, jsonify, send_file
from sqlalchemy import select

from app.access import require_role
from app.database import database
from app.e2e_readiness import website_runtime_unavailable
from app.interactive_actions import apply_interactive_action
from app.interactive_definition import interactive_control
from app.interactive_start import begin_interactive_run
from app.interactive_views import interactive_run_record
from app.mock_run_views import browser_ready
from app.models import MockBrowserTask, MockRun, MockRunSite
from app.requests import json_body

interactive_tests = Blueprint("interactive_tests", __name__, url_prefix="/api/interactive-tests")


@interactive_tests.get("/runs")
@require_role("ADMIN")
def history():
    records = database.session.scalars(
        select(MockRun).where(MockRun.report.has_key("interactive")).order_by(MockRun.created_at.desc(), MockRun.id.desc()).limit(50)
    )
    reason = website_runtime_unavailable()
    if not browser_ready():
        reason = "Der Browser-Prüfer ist noch nicht bereit."
    return jsonify(runs=[interactive_run_record(run) for run in records], prerequisite_error=reason)


@interactive_tests.post("/runs")
@require_role("ADMIN")
def start():
    body = json_body({"request_key", "mode", "confirmed"})
    if not browser_ready():
        abort(503, "Der Browser-Prüfer ist noch nicht bereit.")
    reason = website_runtime_unavailable()
    if reason:
        abort(503, reason)
    return jsonify(interactive_run_record(begin_interactive_run(g.user.id, body))), 202


@interactive_tests.post("/runs/<identifier>/<action>")
@require_role("ADMIN")
def control(identifier, action):
    if not re.fullmatch(r"[a-f0-9]{32}", identifier):
        abort(404)
    body = json_body({"confirmed", "revision"})
    return jsonify(interactive_run_record(apply_interactive_action(identifier, action, body, g.user.id)))


@interactive_tests.get("/runs/<identifier>/report")
@require_role("ADMIN")
def report(identifier):
    if not re.fullmatch(r"[a-f0-9]{32}", identifier):
        abort(404)
    run = database.session.get(MockRun, identifier)
    if run is None or interactive_control(run.report) is None:
        abort(404)
    case = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == identifier)).one()
    tasks = database.session.scalars(select(MockBrowserTask).where(MockBrowserTask.case_id == case.id).order_by(MockBrowserTask.created_at))
    checks = [
        {
            "id": task.id,
            "operation": task.operation,
            "version": task.version,
            "status": task.status,
            "proof": {key: value for key, value in (task.proof or {}).items() if key != "images"},
        }
        for task in tasks
    ]
    value = {"run": interactive_run_record(run), "case": case.report, "control": run.report["interactive"], "browser_checks": checks}
    content = json.dumps(value, ensure_ascii=False, indent=2).encode()
    return send_file(BytesIO(content), mimetype="application/json", as_attachment=True, download_name=f"Interaktiver-Test-{identifier}.json")
