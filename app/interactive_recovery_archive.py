import hashlib
import json

from app.database import database
from app.interactive_definition import interactive_control
from app.models import MockRun


def browser_recovery_receipt(task):
    return {
        "task_id": task.id,
        "version": task.version,
        "error": (task.proof or {}).get("error"),
        "sha256": hashlib.sha256(json.dumps(task.proof, sort_keys=True, ensure_ascii=True).encode()).hexdigest(),
    }


def archived_browser_recovery(case, task):
    if task.status != "FAILED" or task.operation != "review" or (task.proof or {}).get("error") not in {"TEXT_CLIPPED", "LAYOUT_OVERFLOW"}:
        return False
    run = database.session.get(MockRun, case.run_id)
    control = interactive_control(run.report)
    receipt = browser_recovery_receipt(task)
    return any(
        branch.get("result") == "PASSED"
        and branch.get("cleaned_at")
        and branch.get("report", {}).get("complete") is True
        and receipt in branch["report"].get("recovered_browser_proofs", [])
        for branch in control.get("branches", [])
    )
