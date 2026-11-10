import time
import unittest
from datetime import UTC, datetime

from flask import g

from app.admin_test_catalog import unit_tests
from app.build_progress import check_job_lease
from app.database import database
from app.models import Job, JobLog


def save_test_report(report):
    check_job_lease(lock=True)
    job = database.session.get(Job, g.job_envelope["id"])
    if job.kind != "ADMIN_TEST":
        raise ValueError("Testbericht gehört zu einem anderen Auftrag")
    payload = {**job.payload, "report": report}
    if report.get("completed_at"):
        payload.pop("pending_result", None)
    job.payload = payload
    database.session.add(JobLog(job_id=job.id, event="ADMIN_TEST:" + report["status"]))
    database.session.commit()


def run_admin_tests(payload):
    if payload.get("suite") == "lead-flow":
        from app.admin_lead_test import advance_lead_test

        return advance_lead_test()
    if payload.get("suite") != "unit" or not payload.get("test_ids") or any(identifier not in unit_tests for identifier in payload["test_ids"]):
        raise ValueError("Fest definierter Testkatalog erforderlich")
    check_job_lease()
    job = database.session.get(Job, g.job_envelope["id"])
    checks = list(job.payload.get("report", {}).get("checks", []))
    for identifier in payload["test_ids"]:
        database.session.expire_all()
        check_job_lease()
        job = database.session.get(Job, g.job_envelope["id"])
        if job.payload.get("cancel_requested"):
            save_test_report({"status": "CANCELLED", "checks": checks, "completed_at": datetime.now(UTC).isoformat()})
            return
        if any(check["id"] == identifier and check["status"] in {"PASSED", "FAILED"} for check in checks):
            continue
        name, case, method = unit_tests[identifier]
        checks = [check for check in checks if check["id"] != identifier]
        running = {"id": identifier, "name": name, "status": "RUNNING", "duration_ms": None, "message": None}
        save_test_report({"status": "RUNNING", "checks": [*checks, running]})
        started = time.monotonic()
        result = unittest.TestResult()
        case(method).run(result)
        duration = max(0, round((time.monotonic() - started) * 1000))
        failures = result.failures + result.errors
        message = failures[0][1].strip().splitlines()[-1][:500] if failures else None
        status = "PASSED" if result.testsRun == 1 and result.wasSuccessful() and not result.skipped else "FAILED"
        checks.append({**running, "status": status, "duration_ms": duration, "message": message})
        save_test_report({"status": "RUNNING", "checks": checks})
    status = "PASSED" if all(check["status"] == "PASSED" for check in checks) else "FAILED"
    save_test_report({"status": status, "checks": checks, "completed_at": datetime.now(UTC).isoformat()})
