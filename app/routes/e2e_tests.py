import re

from flask import Blueprint, abort, jsonify
from sqlalchemy import select

from app.access import require_role
from app.admin_test_runs import test_run_record
from app.database import database
from app.e2e_history import e2e_history, history_query, history_summary
from app.mock_run_views import run_record
from app.models import Job, MockRun

e2e_tests = Blueprint("e2e_tests", __name__, url_prefix="/api/e2e-tests")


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
    lead, website = None, None
    if summary["scenario"] == "lead-flow":
        lead = test_run_record(database.session.get(Job, int(identifier.removeprefix("lead-"))))
    else:
        website = run_record(database.session.get(MockRun, identifier.removeprefix("website-")))
    return jsonify(summary=summary, lead=lead, website=website)
