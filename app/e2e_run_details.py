import re

from flask import abort, url_for
from sqlalchemy import select

from app.admin_test_runs import test_run_record
from app.database import database
from app.e2e_history import history_query, history_summary
from app.e2e_release_records import mock_recorded_versions
from app.e2e_versions import recorded_versions
from app.mock_run_views import run_record
from app.models import Job, MockRun


def e2e_run_details(identifier):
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
    return {
        "summary": summary,
        "lead": lead,
        "website": website,
        "started_at": started_at,
        "software_versions": versions,
        "report_url": url_for("e2e_tests.full_report", identifier=identifier),
    }
