from datetime import UTC, datetime

from sqlalchemy import select

from app.build_progress import JobLeaseLost, check_job_lease
from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories
from app.mock_catalog import mock_definitions
from app.mock_freelancer import remove_mock_freelancer
from app.mock_preview_retirement import verify_preview_retirement
from app.mock_reset_artifacts import remove_mock_archives
from app.mock_reset_ci import wait_mock_publication_ci
from app.mock_reset_database import reset_case_database
from app.mock_reset_source import purge_mock_preview, remove_mock_source
from app.mock_reset_state import prepare_case_reset, reset_domain, reset_guard
from app.mock_setup import verify_mock_setup
from app.mock_step_evidence import queue_step
from app.mock_step_plan import website_scenario
from app.mock_step_runtime import close_active_case_steps, complete_step_evidence, start_cleanup_step
from app.mock_step_values import measured_report
from app.models import Customer, MockBrowserTask, MockRun, MockRunSite, MockSite


def begin_reset(run_id, error=None):
    run = database.session.scalar(select(MockRun).where(MockRun.id == run_id).with_for_update())
    if not run or run.active_slot != 1:
        return
    close_active_case_steps(run, error)
    now = datetime.now(UTC)
    if measured_report(run.report):
        run.report = {**run.report, "cleanup_step": queue_step(run.report.get("cleanup_step", []), "CLEANUP", now)}
    run.status, run.stage = "RESETTING", "RESETTING"
    if error and run.error is None:
        run.error = error[:160]
    run.updated_at = now
    check_job_lease(lock=True)
    database.session.commit()


def close_browser_tasks(case_id):
    requests, _ = browser_directories()
    tasks = database.session.scalars(select(MockBrowserTask).where(MockBrowserTask.case_id == case_id)).all()
    for task in tasks:
        (requests / (task.id + ".json")).unlink(missing_ok=True)
        if task.status == "PENDING":
            task.status = "FAILED"
    check_job_lease(lock=True)
    database.session.commit()


def reset_case(case):
    if not case.stage.startswith("RESET_"):
        prepare_case_reset(case.id)
        close_browser_tasks(case.id)
    elif case.stage == "RESET_DOMAIN":
        reset_domain(case.id)
    elif case.stage == "RESET_FILES":
        retirement = None
        if case.slug == "target-mock-site-02" and case.report.get("complete") is True and website_scenario(case.report) == "website-flow":
            try:
                retirement = verify_preview_retirement(case.id, False)
            except (JobDeferred, JobLeaseLost):
                raise
            except Exception:
                database.session.rollback()
                with reset_guard(case.id) as (current, _, _):
                    run = database.session.get(MockRun, current.run_id)
                    run.error = run.error or "MOCK_PREVIEW_RETIREMENT_FAILED"
                    current.report = {**current.report, "complete": False}
        result = remove_mock_source(case.id)
        if retirement:
            result["commit"] = retirement["source_commit"]
        with reset_guard(case.id) as (current, _, _):
            current.report = {**current.report, "reset_source": result}
            current.stage = "RESET_CI"
    elif case.stage == "RESET_CI":
        failures = wait_mock_publication_ci(case.id)
        with reset_guard(case.id) as (current, _, _):
            current.report = {**current.report, "reset_ci": {"failed_commits": failures, "checked_at": datetime.now(UTC).isoformat()}}
            if failures:
                run = database.session.get(MockRun, current.run_id)
                run.error = run.error or "MOCK_WEBSITE_CI_FAILED"
            current.stage = "RESET_PREVIEW"
    elif case.stage == "RESET_PREVIEW":
        purge_mock_preview(case.id)
        remove_mock_archives(case.id)
        with reset_guard(case.id) as (current, _, _):
            current.stage = "RESET_DATABASE"
    elif case.stage == "RESET_DATABASE":
        reset_case_database(case.id)
    elif case.stage != "RESET_COMPLETE":
        raise ValueError("Unbekannter Mock-Reset-Schritt")


def reset_mock_run(run_id):
    run = database.session.get(MockRun, run_id)
    cases = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run_id).order_by(MockRunSite.id)).all()
    if not run or run.status != "RESETTING" or len(cases) != 2:
        raise ValueError("Eindeutiger aktiver Mock-Reset fehlt")
    start_cleanup_step(run)
    case = next((case for case in cases if case.stage != "RESET_COMPLETE"), None)
    if case:
        reset_case(case)
        return
    sites = database.session.scalars(select(MockSite).where(MockSite.slug.in_(mock_definitions)).order_by(MockSite.slug)).all()
    verify_mock_setup(sites)
    if database.session.scalar(select(Customer.id).where(Customer.target_id.in_([site.target_id for site in sites]))):
        raise ValueError("Mock-Kundenzuordnung wurde nicht vollständig zurückgesetzt")
    completed = datetime.now(UTC)
    complete_step_evidence(run, cases, completed)
    removed = remove_mock_freelancer(sites, run.requested_by, run.id)
    run.report = {**run.report, "freelancer_cleanup": {"removed": True, "user_id": removed}}
    run.status = "PASSED" if run.error is None and all(case.report.get("complete") is True for case in cases) else "FAILED"
    run.active_slot, run.stage, run.completed_at = None, "COMPLETE", completed
    run.updated_at = run.completed_at
    check_job_lease(lock=True)
    database.session.commit()
