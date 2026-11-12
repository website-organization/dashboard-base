import os
from datetime import UTC, datetime
from time import perf_counter

from flask import g

from app.admin_lead_fixture import cleanup_lead_fixture
from app.admin_test_runner import save_test_report
from app.build_progress import JobLeaseLost, check_job_lease
from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories
from app.models import Job


def cleanup_or_wait(state):
    try:
        cleanup_lead_fixture(state)
    except JobLeaseLost:
        raise
    except Exception:
        database.session.rollback()
        result = database.session.get(Job, g.job_envelope["id"]).payload.get("pending_result", {})
        checks = [
            *[check for check in result.get("checks", []) if check.get("id") != "cleanup"],
            {
                "id": "cleanup",
                "name": "Eigene Testkontakte und Zugänge entfernen",
                "status": "RUNNING",
                "duration_ms": None,
                "message": "Bereinigung wird erneut versucht.",
            },
        ]
        save_test_report({**result, "status": "RUNNING", "checks": checks, "error": "OWN_TEST_CLEANUP_PENDING"})
        raise JobDeferred("ADMIN_LEAD_CLEANUP_PENDING", 15) from None


def lead_browser_directories(state):
    try:
        return browser_directories()
    except (ValueError, OSError):
        if not state:
            raise
        if datetime.now(UTC) < datetime.fromisoformat(state["expires_at"]):
            raise JobDeferred("ADMIN_LEAD_BROWSER_UNAVAILABLE", 15) from None
        cleanup_or_wait(state)
        check_job_lease(lock=True)
        job = database.session.get(Job, g.job_envelope["id"])
        result = {"status": "FAILED", "checks": [], "images": [], "error": "LEAD_BROWSER_UNAVAILABLE"}
        job.payload = {**job.payload, "pending_result": job.payload.get("pending_result") or result}
        save_test_report({"status": "RUNNING", "checks": [], "error": "LEAD_BROWSER_UNAVAILABLE"})
        raise JobDeferred("ADMIN_LEAD_BROWSER_UNAVAILABLE", 15) from None


def finish_lead_result(state, requests, result):
    started = perf_counter()
    cleanup_or_wait(state)
    for suffix in [".json", ".pending"]:
        path = requests / (state["task_id"] + suffix)
        if path.is_symlink() or path.exists() and path.stat().st_uid != os.geteuid():
            raise ValueError("Fremder Browserauftrag darf nicht bereinigt werden")
        path.unlink(missing_ok=True)
    check_job_lease(lock=True)
    job = database.session.get(Job, g.job_envelope["id"])
    checks = [
        *[check for check in result["checks"] if check.get("id") != "cleanup"],
        {
            "id": "cleanup",
            "name": "Eigene Testkontakte und Zugänge entfernt",
            "status": "PASSED",
            "duration_ms": round((perf_counter() - started) * 1000),
            "message": None,
        },
    ]
    save_test_report(
        {
            **result,
            "checks": checks,
            "status": "CANCELLED" if job.payload.get("cancel_requested") else result["status"],
            "completed_at": datetime.now(UTC).isoformat(),
        }
    )
