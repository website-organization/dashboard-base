import re
from datetime import UTC, datetime

from flask import abort
from sqlalchemy import select

from app.admin_lead_progress import lead_report_progress
from app.admin_test_catalog import unit_catalog, unit_tests
from app.database import database
from app.mock_run_views import browser_ready
from app.models import AuditLog, Job
from app.queue import enqueue
from app.test_start_guard import lock_test_start, require_idle_test_runtime
from app.unit_reports import grouped_report


def test_run_record(job):
    report = job.payload.get("report", {})
    if job.payload["suite"] == "lead-flow":
        report = lead_report_progress(job, report)
    status = report.get("status", job.status)
    if job.status == "FAILED":
        status = "FAILED"
    elif job.payload.get("cancel_requested") and not report.get("completed_at"):
        status = "CANCELLING"
    return {
        "id": job.id,
        "suite": job.payload["suite"],
        "status": status,
        "requested_at": job.payload["requested_at"],
        "completed_at": report.get("completed_at"),
        "checks": report.get("checks", []),
        "groups": grouped_report(job.payload["test_ids"], report.get("checks", []), status) if job.payload["suite"] == "unit" else [],
        "total": len(job.payload["test_ids"]) if job.payload["suite"] == "unit" else 8,
        "error": job.last_error or report.get("error"),
        "screenshots": [
            {"label": image["name"], "url": f"/api/tests/runs/{job.id}/images/{index}"} for index, image in enumerate(report.get("images", []))
        ],
    }


def test_catalog():
    jobs = database.session.scalars(select(Job).where(Job.kind == "ADMIN_TEST").order_by(Job.id.desc()).limit(20))
    return {"unit_tests": unit_catalog(), "e2e_ready": browser_ready(), "runs": [test_run_record(job) for job in jobs]}


def begin_test_run(body, actor_id, sequence_id=None):
    key, suite = body.get("request_key"), body.get("suite")
    selected = body.get("test_ids")
    if body.get("confirmed") is not True or not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{32}", key):
        abort(400, "Eindeutiger bestätigter Testauftrag erforderlich.")
    if not isinstance(suite, str) or suite not in {"unit", "lead-flow"}:
        abort(400, "Unbekannter Testkatalog.")
    if suite == "unit" and (
        not isinstance(selected, list)
        or not 1 <= len(selected) <= len(unit_tests)
        or any(not isinstance(identifier, str) or identifier not in unit_tests for identifier in selected)
        or len(set(selected)) != len(selected)
    ):
        abort(400, "Bitte ausschließlich vorhandene Unit-Tests auswählen.")
    if suite == "lead-flow" and selected != []:
        abort(400, "Dieser E2E-Ablauf hat keine frei wählbaren Testschritte.")
    lock_test_start()
    deduplication = "admin-test:" + key
    existing = database.session.scalar(select(Job).where(Job.deduplication_key == deduplication))
    if existing:
        if existing.kind != "ADMIN_TEST" or existing.payload["suite"] != suite or existing.payload["test_ids"] != selected:
            abort(409, "Der Testauftrag gehört zu einer anderen Auswahl.")
        return existing
    if suite == "lead-flow" and not browser_ready():
        abort(503, "Der E2E-Browser muss bereit sein.")
    require_idle_test_runtime(sequence_id)
    payload = {
        "suite": suite,
        "test_ids": selected,
        "requested_by": actor_id,
        "requested_at": datetime.now(UTC).isoformat(),
        "report": {"status": "QUEUED", "checks": []},
    }
    identifier = enqueue("ADMIN_TEST", deduplication, payload)
    database.session.add(AuditLog(actor_id=actor_id, action="ADMIN_TEST_REQUESTED", entity="test:" + str(identifier)))
    database.session.commit()
    return database.session.get(Job, identifier)
