from app.admin_test_runs import test_run_record
from app.database import database
from app.mock_step_plan import website_scenarios
from app.mock_step_views import website_step_progress
from app.models import Job, MockRun


def run_progress(scenario, identifier, status):
    if scenario in website_scenarios and status in {"QUEUED", "RUNNING", "RESETTING", "CANCELLING"}:
        return website_step_progress(database.session.get(MockRun, identifier.removeprefix("website-")))
    if scenario != "lead-flow" or status not in {"QUEUED", "RUNNING", "CANCELLING"}:
        return None
    job = database.session.get(Job, int(identifier.removeprefix("lead-")))
    record = test_run_record(job)
    checks = record["checks"]
    running = next((check["name"] for check in checks if check["status"] == "RUNNING"), None)
    completed = sum(check["status"] in {"PASSED", "FAILED"} for check in checks)
    phase = running or (
        "Eigene Testdaten bereinigen"
        if job.payload.get("pending_result")
        else "Browserbilder und Geschäftszustand prüfen"
        if completed >= 6
        else "Auf den Browser-Prüfer warten"
    )
    return {"completed": completed, "total": record["total"], "phase": phase}
