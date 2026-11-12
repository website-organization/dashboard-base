import hashlib
from datetime import UTC, datetime

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.job_action_required import JobActionRequired
from app.job_history import requeue_job
from app.mock_run_reset import begin_reset
from app.mock_step_plan import website_scenario
from app.models import AuditLog, Job, JobLog, MockRun, MockRunSite


def sequence_child_key(parent, scenario):
    return hashlib.sha256((str(parent.id) + ":" + parent.payload["request_key"] + ":" + scenario).encode()).hexdigest()[:32]


def owned_sequence_child(parent, scenario):
    key = sequence_child_key(parent, scenario)
    if scenario == "lead-flow":
        child = database.session.scalar(select(Job).where(Job.deduplication_key == "admin-test:" + key))
        if child and (
            child.kind != "ADMIN_TEST"
            or child.payload.get("suite") != scenario
            or child.payload.get("requested_by") != parent.payload["requested_by"]
        ):
            raise JobActionRequired("E2E_CHILD_OWNERSHIP_INVALID")
    else:
        child = database.session.scalar(select(MockRun).where(MockRun.request_key == key))
        if child and (child.requested_by != parent.payload["requested_by"] or website_scenario(child.report) != scenario):
            raise JobActionRequired("E2E_CHILD_OWNERSHIP_INVALID")
    return child


def sequence_child_reference(scenario, child):
    return ("lead-" if scenario == "lead-flow" else "website-") + str(child.id)


def sequence_child_outcome(scenario, child):
    if scenario == "lead-flow":
        report = child.payload.get("report", {})
        cleanup = not child.payload.get("state") or any(
            check.get("id") == "cleanup" and check.get("status") == "PASSED" for check in report.get("checks", [])
        )
        if child.status == "FAILED" and not child.payload.get("state"):
            return "FAILED"
        if child.status == "DONE" and report.get("completed_at") and cleanup and not child.payload.get("pending_result"):
            return report["status"] if report.get("status") in {"PASSED", "FAILED", "CANCELLED"} else "FAILED"
    elif child.active_slot is None and child.status in {"PASSED", "FAILED"}:
        cases = list(database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == child.id)))
        if not child.completed_at or len(cases) != 2 or any(case.stage != "RESET_COMPLETE" for case in cases):
            raise JobActionRequired("E2E_CHILD_CLEANUP_UNCONFIRMED")
        return "CANCELLED" if child.error == "ADMIN_CANCELLED" else child.status
    return None


def cancel_sequence_child(parent, scenario, child):
    check_job_lease(lock=True)
    if scenario != "lead-flow":
        begin_reset(child.id, "ADMIN_CANCELLED")
    elif child.status in {"PENDING", "RUNNING", "FAILED"} and not child.payload.get("cancel_requested"):
        child.payload = {**child.payload, "cancel_requested": True}
        database.session.add(AuditLog(actor_id=parent.payload["requested_by"], action="ADMIN_TEST_CANCELLED", entity="test:" + str(child.id)))
        database.session.commit()


def recover_sequence_lead(parent, child):
    if not child.payload.get("state"):
        return False
    if child.status not in {"FAILED", "DONE"}:
        return bool(child.payload.get("pending_result"))
    check_job_lease(lock=True)
    status = "CANCELLED" if parent.payload.get("cancel_requested") else "FAILED"
    report = child.payload.get("report", {})
    result = {
        "status": status,
        "checks": report.get("checks", []),
        "images": report.get("images", []),
        "error": report.get("error") or "E2E_CHILD_INTERRUPTED",
    }
    child.payload = {
        **child.payload,
        "pending_result": child.payload.get("pending_result") or result,
        "report": {**report, "status": "RUNNING", "completed_at": None},
    }
    requeue_job(child)
    database.session.add(JobLog(job_id=child.id, event="E2E_SEQUENCE_CLEANUP_RECOVERED"))
    check_job_lease(lock=True)
    database.session.commit()
    return True


def sequence_result(scenario, child, status):
    completed = child.payload.get("report", {}).get("completed_at") if scenario == "lead-flow" else child.completed_at.isoformat()
    return {
        "scenario": scenario,
        "run_id": sequence_child_reference(scenario, child),
        "status": status,
        "completed_at": completed or datetime.now(UTC).isoformat(),
    }
