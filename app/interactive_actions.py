from flask import abort
from sqlalchemy import select

from app.database import database
from app.interactive_completion import interactive_cleanup_result
from app.interactive_definition import interactive_control, interactive_terminal
from app.interactive_state import locked_interactive_run, record_interactive_event, save_interactive_control
from app.job_deferred import JobDeferred
from app.mock_reset_jobs import cancel_case_jobs
from app.mock_run_dispatch import run_lock
from app.mock_run_reset import begin_reset
from app.models import MockRunSite


def apply_interactive_action(identifier, action, body, actor_id):
    if body.get("confirmed") is not True or type(body.get("revision")) is not int:
        abort(400, "Aktion für die aktuelle Testversion ausdrücklich bestätigen.")
    if action not in {"continue", "cancel", "cleanup"}:
        abort(404)
    try:
        with run_lock(identifier):
            run = locked_interactive_run(identifier)
            control = interactive_control(run.report)
            if body["revision"] != control["revision"]:
                abort(409, "Der Testlauf wurde inzwischen geändert. Bitte die aktuelle Etappe prüfen.")
            if run.active_slot != 1 or run.status == "RESETTING":
                abort(409, "Der Testlauf ist bereits bereinigt oder wird gerade bereinigt.")
            if action == "continue":
                if control["status"] != "PAUSED":
                    abort(409, "Continue ist nur am aktuellen Haltepunkt möglich.")
                save_interactive_control(run, status="RUNNING", continue_revision=control["revision"] + 1)
            elif action == "cancel":
                if control["status"] in interactive_terminal:
                    abort(409, "Der fachliche Durchlauf ist bereits beendet.")
                record_interactive_event(run, "CANCELLED", actor_id=actor_id)
                case = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id)).one()
                if case.customer_id:
                    cancel_case_jobs(case.customer_id)
                save_interactive_control(run, status="CANCELLED", result="CANCELLED", continue_revision=None)
            else:
                record_interactive_event(run, "CLEANUP_REQUESTED", actor_id=actor_id)
                case = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id)).one()
                result = interactive_cleanup_result(run, case)
                save_interactive_control(run, status="CLEANING", result=result, continue_revision=None)
            database.session.commit()
            if action == "cleanup" or action == "cancel" and control["mode"] == "AUTOMATIC":
                begin_reset(identifier, "ADMIN_CANCELLED" if action == "cancel" else None)
            return run
    except JobDeferred:
        abort(409, "Eine Testaktion wird gerade abgeschlossen. Bitte kurz warten und aktualisieren.")
