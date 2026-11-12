from datetime import UTC, datetime

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.job_deferred import JobDeferred
from app.mock_run_state import owned_run_site
from app.mock_step_evidence import finish_step, start_step, wait_step
from app.mock_step_plan import active_step_statuses, case_step_plan, website_scenario
from app.mock_step_values import checked_step_entries, measured_report
from app.models import MockRun, MockRunSite


def start_case_step(identifier):
    case, run, _, _ = owned_run_site(identifier, locked=True)
    check_job_lease(lock=True)
    if run.status == "RESETTING":
        raise JobDeferred("MOCK_SCENARIO_PENDING", 2)
    if case.stage not in case_step_plan(case.slug, website_scenario(case.report)):
        raise ValueError("Aktueller Schritt gehört nicht zum eigenen Website-Ablauf")
    if measured_report(case.report):
        now = datetime.now(UTC)
        entries = start_step(case.report.get("step_evidence", []), case.stage, now)
        case.report = {**case.report, "step_evidence": entries}
        run.status, run.stage, run.updated_at = "RUNNING", case.stage, now
        database.session.commit()


def record_case_event(identifier, stage, *, wait_reason=None, error=None):
    if identifier is None:
        return
    case, run, _, _ = owned_run_site(identifier, locked=True)
    check_job_lease(lock=True)
    if run.status == "RESETTING" or case.stage != stage or not measured_report(case.report):
        return
    if stage not in case_step_plan(case.slug, website_scenario(case.report)):
        return
    entries = case.report.get("step_evidence", [])
    now = datetime.now(UTC)
    entries = finish_step(entries, stage, "FAILED", now, error) if error else wait_step(entries, stage, wait_reason, now)
    case.report = {**case.report, "step_evidence": entries}
    database.session.commit()


def close_active_case_steps(run, error):
    cases = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id).with_for_update())
    now = datetime.now(UTC)
    for case in cases:
        if not measured_report(case.report):
            continue
        entries = checked_step_entries(case.report.get("step_evidence", []))
        for entry in entries:
            if entry["status"] in active_step_statuses:
                status = "CANCELLED" if error == "ADMIN_CANCELLED" else "FAILED"
                entries = finish_step(entries, entry["id"], status, now, error or "MOCK_STEP_INTERRUPTED")
        case.report = {**case.report, "step_evidence": entries}


def start_cleanup_step(run):
    check_job_lease(lock=True)
    if measured_report(run.report):
        run.report = {**run.report, "cleanup_step": start_step(run.report.get("cleanup_step", []), "CLEANUP", datetime.now(UTC))}
        database.session.commit()


def record_cleanup_pause(identifier, reason, error=None):
    run = database.session.scalar(select(MockRun).where(MockRun.id == identifier).with_for_update())
    check_job_lease(lock=True)
    if run is None or run.active_slot != 1 or run.status != "RESETTING":
        return
    report = dict(run.report)
    if error:
        report["reset_error"] = error
    if measured_report(report):
        report["cleanup_step"] = wait_step(report.get("cleanup_step", []), "CLEANUP", reason, datetime.now(UTC), error)
    run.report = report
    database.session.commit()


def complete_step_evidence(run, cases, now):
    if not measured_report(run.report):
        return
    if len(cases) != 2 or {case.slug for case in cases} != {"target-mock-site-01", "target-mock-site-02"}:
        run.error = run.error or "MOCK_STEP_EVIDENCE_INCOMPLETE"
    for case in cases:
        try:
            entries = checked_step_entries(case.report.get("step_evidence", []))
            complete = website_scenario(case.report) == website_scenario(run.report)
            complete = complete and [entry["id"] for entry in entries] == case_step_plan(case.slug, website_scenario(case.report))
            complete = complete and all(entry["status"] == "PASSED" for entry in entries)
        except ValueError:
            complete = False
        if not measured_report(case.report) or not complete:
            run.error = run.error or "MOCK_STEP_EVIDENCE_INCOMPLETE"
    run.report = {**run.report, "cleanup_step": finish_step(run.report.get("cleanup_step", []), "CLEANUP", "PASSED", now), "reset_error": None}
