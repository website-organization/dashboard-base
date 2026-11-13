from datetime import UTC, datetime

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.interactive_definition import interactive_branches, interactive_control
from app.interactive_setup import verify_interactive_setup
from app.interactive_state import record_interactive_event, save_interactive_control
from app.mock_freelancer import remove_mock_freelancer
from app.mock_run_reset import reset_case
from app.models import Customer, MockRunSite


def reset_interactive_run(run):
    cases = list(database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id)))
    if len(cases) != 1:
        raise ValueError("Genau eine eigene interaktive Testwebsite erforderlich")
    case = cases[0]
    if case.stage != "RESET_COMPLETE":
        reset_case(case)
        return
    site = verify_interactive_setup()
    if database.session.scalar(select(Customer.id).where(Customer.target_id == site.target_id)):
        raise ValueError("Der eigene interaktive Testkunde wurde nicht vollständig bereinigt")
    control = interactive_control(run.report)
    result = control.get("result", "CANCELLED")
    if run.error and result in {"PASSED", "REJECTED"}:
        result = "FAILED"
    archive = {
        "branch": interactive_branches[control["branch_index"]] if control["mode"] == "AUTOMATIC" else "INTERACTIVE",
        "result": result,
        "admin_changes": control["admin_changes"],
        "updates": control["updates"],
        "report": case.report,
        "cleaned_at": datetime.now(UTC).isoformat(),
    }
    branches = [*control["branches"], archive]
    again = control["mode"] == "AUTOMATIC" and result in {"PASSED", "REJECTED"} and control["branch_index"] + 1 < len(interactive_branches)
    if again:
        case.stage, case.report = "PREPARE", {}
        case.invoice_message, case.invoice_message_sha256 = None, None
        run.status, run.stage, run.error = "RUNNING", "PREPARE", None
        save_interactive_control(
            run,
            status="RUNNING",
            result=None,
            branches=branches,
            branch_index=control["branch_index"] + 1,
            admin_changes=0,
            updates=0,
            continue_revision=None,
            cleanup_status=None,
            cleanup_error=None,
        )
        record_interactive_event(run, "NEXT_AUTOMATIC_BRANCH", branch_index=control["branch_index"] + 1)
    else:
        removed = remove_mock_freelancer([site], run.requested_by, run.id)
        run.report = {**run.report, "freelancer_cleanup": {"removed": True, "user_id": removed}}
        run.active_slot, run.stage = None, "COMPLETE"
        run.completed_at = datetime.now(UTC)
        if control["mode"] == "AUTOMATIC" and result == "PASSED":
            expected = [
                ("NOT_SUITABLE", "REJECTED", 0, 0),
                ("REJECTED", "REJECTED", 0, 0),
                ("DIRECT_APPROVAL", "PASSED", 0, 3),
                ("CHANGES", "PASSED", 3, 3),
            ]
            observed = [(item["branch"], item["result"], item["admin_changes"], item["updates"]) for item in branches]
            if observed != expected:
                run.error, result = "INTERACTIVE_AUTOMATIC_INCOMPLETE", "FAILED"
        run.status = "PASSED" if result in {"PASSED", "REJECTED"} and not run.error else "FAILED"
        save_interactive_control(run, status=result, result=result, branches=branches, cleanup_status="PASSED", cleanup_error=None)
        record_interactive_event(run, "CLEANUP_COMPLETED")
    check_job_lease(lock=True)
    database.session.commit()
