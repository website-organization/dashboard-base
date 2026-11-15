from sqlalchemy import select

from app.database import database
from app.interactive_browser import require_completed_browser_tasks
from app.interactive_definition import interactive_control, interactive_terminal
from app.interactive_state import record_interactive_event
from app.mock_browser_proof import browser_proof
from app.mock_reset_jobs import case_jobs
from app.mock_run_checks import live_version, publication_version
from app.models import Job, MockBrowserTask, PortalRequest, UpdateRequest


def interactive_cleanup_result(run, case):
    control = interactive_control(run.report)
    if control.get("result") or control["status"] in interactive_terminal:
        return control.get("result") or control["status"]
    if control["mode"] != "INTERACTIVE" or case.stage != "UPDATE" or run.error:
        return "CANCELLED"
    selected = case.report.get("updated" if control["updates"] else "initial")
    if not isinstance(selected, dict) or not isinstance(selected.get("publication"), dict) or type(selected.get("build_id")) is not int:
        return "CANCELLED"
    if not {"commit", "sequence"} <= selected["publication"].keys():
        return "CANCELLED"
    pending = (
        select(PortalRequest.id)
        .join(UpdateRequest)
        .where(PortalRequest.customer_id == case.customer_id, UpdateRequest.id > case.report.get("update_baseline_id", 0))
    )
    kinds = ["BUILD", "PREVIEW", "UPDATE", "INVOICE", "MAIL", "PAYMENT_MATCH", "PUBLISH"]
    jobs = case_jobs(case.customer_id).where(Job.kind.in_(kinds), Job.status.in_(["PENDING", "RUNNING"]))
    if not live_version(case, selected["publication"]) or database.session.scalar(pending) or database.session.scalar(jobs):
        return "CANCELLED"
    identifier = case.report.get("updated_live_task_id" if control["updates"] else "initial_live_task_id")
    task = database.session.get(MockBrowserTask, identifier) if identifier else None
    version = publication_version(selected["build_id"], selected["publication"])
    if not task or (task.case_id, task.operation, task.version, task.status) != (case.id, "live", version, "PASSED"):
        return "CANCELLED"
    try:
        browser_proof(task.proof, task, run.id)
        receipts = require_completed_browser_tasks(case)
    except ValueError:
        run.error = "BROWSER_EVIDENCE_INCOMPLETE"
        record_interactive_event(run, "FAILED", stage=case.stage, error=run.error)
        return "FAILED"
    case.report = {**case.report, "complete": True, "recovered_browser_proofs": receipts}
    record_interactive_event(run, "INTERACTIVE_FINISHED", updates=control["updates"], admin_changes=control["admin_changes"])
    return "PASSED"
