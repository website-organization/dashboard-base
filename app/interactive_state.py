from datetime import UTC, datetime

from flask import abort
from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.interactive_definition import interactive_control, interactive_steps, interactive_terminal, interactive_transitions
from app.interactive_inventory import interactive_view_evidence
from app.models import MockRun


def locked_interactive_run(identifier):
    run = database.session.scalar(select(MockRun).where(MockRun.id == identifier).with_for_update().execution_options(populate_existing=True))
    if run is None or interactive_control(run.report) is None:
        abort(404, "Interaktiver Testlauf nicht gefunden.")
    return run


def save_interactive_control(run, **changes):
    control = interactive_control(run.report)
    if control is None:
        raise ValueError("Interaktive Steuerung fehlt")
    control = {**control, **changes, "revision": control["revision"] + 1}
    run.report = {**run.report, "interactive": control}
    run.updated_at = datetime.now(UTC)
    return control


def record_interactive_event(run, event, **details):
    control = interactive_control(run.report)
    if control is None:
        raise ValueError("Interaktive Steuerung fehlt")
    entries = [*control.get("events", []), {"event": event, "at": datetime.now(UTC).isoformat(), **details}]
    return save_interactive_control(run, events=entries)


def interactive_transition(case, stage, **proof):
    if stage not in interactive_steps:
        raise ValueError("Bekannte interaktive Etappe erforderlich")
    run = locked_interactive_run(case.run_id)
    control = interactive_control(run.report)
    if run.status == "RESETTING" or control["status"] in interactive_terminal | {"CLEANING"}:
        abort(409, "Der Testlauf nimmt keine neuen Geschäftsaktionen mehr an.")
    previous = case.stage
    if stage not in interactive_transitions.get(previous, set()):
        raise ValueError("Interaktive Geschäftsaktionen dürfen keine Etappe überspringen")
    view = interactive_view_evidence(case, stage, {**case.report, **proof})
    if view is not None:
        proof = {**proof, "view_evidence": [*case.report.get("view_evidence", []), view]}
    case.stage = stage
    case.report = {**case.report, **proof}
    run.stage, run.status = stage, "RUNNING"
    record_interactive_event(run, "STEP_COMPLETED", stage=previous, next_stage=stage)
    save_interactive_control(run, status="RUNNING", continue_revision=None, waiting_for=None)
    check_job_lease(lock=True)
    database.session.commit()


def interactive_permission(case):
    run = locked_interactive_run(case.run_id)
    control = interactive_control(run.report)
    if run.status == "RESETTING" or control["status"] in interactive_terminal | {"CLEANING"}:
        return False
    if control["mode"] == "AUTOMATIC" or control.get("continue_revision") == control["revision"]:
        return True
    if control["status"] != "PAUSED" or control.get("waiting_for") != case.stage:
        save_interactive_control(run, status="PAUSED", waiting_for=case.stage)
        database.session.commit()
    return False
