from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.build_progress import JobLeaseLost, check_job_lease
from app.database import database
from app.e2e_release_records import record_mock_execution
from app.interactive_browser import require_completed_browser_tasks
from app.interactive_definition import interactive_control, interactive_terminal
from app.interactive_lead import assign_interactive_lead, observe_interactive_lead
from app.interactive_portal import portal_steps
from app.interactive_reply import answer_interactive_question
from app.interactive_reset import reset_interactive_run
from app.interactive_review import inspect_interactive_build, review_interactive_build
from app.interactive_state import locked_interactive_run, record_interactive_event, save_interactive_control
from app.job_deferred import JobDeferred
from app.mock_reset_jobs import cancel_case_jobs
from app.mock_run_reset import begin_reset
from app.models import MockRunSite

interactive_handlers = {
    "PREPARE": assign_interactive_lead,
    "LEAD": observe_interactive_lead,
    "INITIAL_BUILD": inspect_interactive_build,
    "ADMIN_REVIEW": review_interactive_build,
    "UPDATED_BUILD": lambda case: inspect_interactive_build(case, updated=True),
    "UPDATED_REVIEW": lambda case: review_interactive_build(case, updated=True),
    "UPDATE_REPLY": answer_interactive_question,
    **portal_steps,
}


def finish_interactive_branch(run, case):
    control = interactive_control(run.report)
    if case.stage == "COMPLETE" and control["status"] not in interactive_terminal:
        recoveries = require_completed_browser_tasks(case)
        case.report = {**case.report, "recovered_browser_proofs": recoveries}
        save_interactive_control(run, status="PASSED", continue_revision=None)
        record_interactive_event(run, "BRANCH_PASSED")
        database.session.commit()
    control = interactive_control(run.report)
    if control["status"] in interactive_terminal and control["mode"] == "AUTOMATIC":
        save_interactive_control(run, result=control["status"], status="CLEANING")
        database.session.commit()
        begin_reset(run.id, run.error)
        return True
    return control["status"] not in interactive_terminal


def advance_interactive_run(identifier):
    check_job_lease()
    run = locked_interactive_run(identifier)
    if run.active_slot != 1:
        database.session.rollback()
        return
    record_mock_execution(run)
    try:
        if run.status == "RESETTING":
            reset_interactive_run(run)
        else:
            case = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id)).one()
            control = interactive_control(run.report)
            if control["status"] in interactive_terminal:
                if not finish_interactive_branch(run, case):
                    database.session.rollback()
                    return
            elif case.stage == "COMPLETE":
                finish_interactive_branch(run, case)
            else:
                action = interactive_handlers.get(case.stage)
                if action is None:
                    raise ValueError("Unbekannte interaktive Testetappe")
                database.session.commit()
                action(case)
                run = locked_interactive_run(identifier)
                finish_interactive_branch(run, case)
    except (JobDeferred, JobLeaseLost):
        raise
    except Exception as error:
        database.session.rollback()
        check_job_lease(lock=True)
        run = locked_interactive_run(identifier)
        detail = error.description if isinstance(error, HTTPException) else str(error) if isinstance(error, ValueError) else type(error).__name__
        detail = f"{type(error).__name__}: {detail}"[:1000]
        if run.status == "RESETTING":
            save_interactive_control(run, cleanup_status="RETRYING", cleanup_error=detail)
        else:
            case = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id)).one()
            if case.customer_id:
                cancel_case_jobs(case.customer_id)
            run.error = type(error).__name__
            save_interactive_control(run, status="FAILED", continue_revision=None)
            record_interactive_event(run, "FAILED", stage=case.stage, error=detail)
        database.session.commit()
        if run.status != "RESETTING" and interactive_control(run.report)["mode"] == "AUTOMATIC":
            finish_interactive_branch(run, case)
    database.session.rollback()
    run = locked_interactive_run(identifier)
    control = interactive_control(run.report)
    active = run.active_slot == 1 and (run.status == "RESETTING" or control["status"] not in interactive_terminal)
    database.session.rollback()
    if active:
        raise JobDeferred("MOCK_SCENARIO_PENDING", 5)
