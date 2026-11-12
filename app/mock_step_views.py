import json

from sqlalchemy import select

from app.database import database
from app.e2e_execution_logs import execution_log_query
from app.mock_step_plan import active_step_statuses, case_step_plan, terminal_step_statuses, website_scenario
from app.mock_step_records import recorded_cleanup, recorded_steps
from app.mock_step_values import measured_report
from app.models import JobLog, MockRunSite


def recorded_build_diagnostics(case):
    entries = case.report.get("build_diagnostics", [])
    if not isinstance(entries, list):
        return []
    return [
        {
            "build_id": entry["build_id"],
            "status": entry["status"],
            "commit": entry.get("commit"),
            "details_json": json.dumps(
                {key: value for key, value in entry.items() if key not in {"build_id", "status", "commit"}}, ensure_ascii=False, sort_keys=True
            ),
        }
        for entry in entries
        if isinstance(entry, dict)
        and type(entry.get("build_id")) is int
        and entry["build_id"] > 0
        and isinstance(entry.get("status"), str)
        and (entry.get("commit") is None or isinstance(entry["commit"], str))
    ]


def mock_run_logs(identifier):
    rows = list(database.session.scalars(execution_log_query("website-" + identifier).order_by(JobLog.id.desc()).limit(201)))
    return {
        "logs": [{"event": row.event, "created_at": row.created_at.isoformat()} for row in reversed(rows[:200])],
        "logs_truncated": len(rows) > 200,
    }


def website_step_progress(run):
    if run is None or not measured_report(run.report):
        return None
    cases = list(database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id)))
    if len(cases) != 2:
        return None
    rows = [(case.slug, step) for case in cases for step in recorded_steps(case.report, case_step_plan(case.slug, website_scenario(case.report)))]
    cleanup = recorded_cleanup(run.report)
    steps = [step for _, step in rows] + [cleanup]
    if run.status == "RESETTING":
        phase = "Eigene Daten und Veröffentlichungen bereinigen"
        if cleanup["status"] == "NOT_RUN":
            phase = "Auf den Beginn der Bereinigung warten"
        elif cleanup["status"] == "RETRYING":
            phase += " · Wiederholung nach Fehler"
        elif cleanup["status"] == "WAITING":
            phase += " · wartet auf zugehörige Verarbeitung"
    else:
        current = next(((slug, step) for slug, step in rows if step["status"] in active_step_statuses), None)
        phase = current[0] + " · " + current[1]["name"] if current else "Auf den nächsten Website-Prüfschritt warten"
        if current and current[1]["status"] == "WAITING":
            phase += " · wartet auf zugehörige Verarbeitung"
    return {"completed": sum(step["status"] in terminal_step_statuses for step in steps), "total": len(steps), "phase": phase}
