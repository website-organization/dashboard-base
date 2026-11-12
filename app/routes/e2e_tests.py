import re

from flask import Blueprint, abort, g, jsonify
from sqlalchemy import select

from app.access import require_role
from app.admin_test_runs import test_run_record
from app.database import database
from app.e2e_history import e2e_history, history_query, history_summary
from app.e2e_release_records import mock_recorded_versions
from app.e2e_sequence_state import begin_sequence, cancel_sequence
from app.e2e_sequence_views import e2e_catalog, sequence_by_id, sequence_page, sequence_record
from app.e2e_versions import recorded_versions
from app.mock_run_views import run_record
from app.models import Job, MockRun
from app.requests import json_body

e2e_tests = Blueprint("e2e_tests", __name__, url_prefix="/api/e2e-tests")


@e2e_tests.get("/catalog")
@require_role("ADMIN")
def catalog():
    return jsonify(e2e_catalog())


@e2e_tests.get("/sequences")
@require_role("ADMIN")
def selections():
    return jsonify(sequence_page())


@e2e_tests.post("/sequences")
@require_role("ADMIN")
def start_selection():
    return jsonify(sequence_record(begin_sequence(json_body({"confirmed", "test_ids", "request_key"}), g.user.id))), 202


@e2e_tests.get("/sequences/<int:identifier>")
@require_role("ADMIN")
def selection(identifier):
    return jsonify(sequence_by_id(identifier))


@e2e_tests.post("/sequences/<int:identifier>/cancel")
@require_role("ADMIN")
def cancel_selection(identifier):
    if json_body({"confirmed"}).get("confirmed") is not True:
        abort(400, "Auswahlabbruch ausdrücklich bestätigen")
    return jsonify(sequence_record(cancel_sequence(identifier, g.user.id)))


@e2e_tests.get("")
@require_role("ADMIN")
def history():
    return jsonify(e2e_history())


@e2e_tests.get("/runs/<identifier>")
@require_role("ADMIN")
def details(identifier):
    if not re.fullmatch(r"website-[a-f0-9]{32}|lead-[1-9][0-9]{0,9}", identifier):
        abort(404)
    query = history_query()
    row = database.session.execute(select(query).where(query.c.id == identifier)).one_or_none()
    if row is None:
        abort(404)
    summary = history_summary(row)
    lead, website, started_at, versions = None, None, None, []
    if summary["scenario"] == "lead-flow":
        job = database.session.get(Job, int(identifier.removeprefix("lead-")))
        lead = test_run_record(job)
        started_at = job.payload.get("execution_started_at")
        versions = recorded_versions(job.payload.get("backend_versions"), [job.payload.get("report", {}).get("software_versions", [])])
    else:
        run = database.session.get(MockRun, identifier.removeprefix("website-"))
        website = run_record(run)
        started_at, versions = run.report.get("started_at"), mock_recorded_versions(run)
    return jsonify(summary=summary, lead=lead, website=website, started_at=started_at, software_versions=versions)
