import json
import os
from datetime import UTC, datetime

from flask import current_app, g
from sqlalchemy import select

from app.admin_lead_fixture import lead_browser_request, prepare_lead_fixture
from app.admin_lead_proof import lead_checks, validate_lead_proof
from app.admin_lead_recovery import cleanup_or_wait, lead_browser_directories
from app.admin_test_runner import save_test_report
from app.build_progress import check_job_lease
from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import publish_browser_request
from app.models import Customer, Job, Target


def advance_lead_test():
    check_job_lease()
    job = database.session.get(Job, g.job_envelope["id"])
    if job.payload.get("report", {}).get("completed_at"):
        return
    if job.payload.get("cancel_requested") and not job.payload.get("state"):
        save_test_report({"status": "CANCELLED", "checks": [], "completed_at": datetime.now(UTC).isoformat()})
        return
    directories = lead_browser_directories(job.payload.get("state"))
    if directories is None:
        return
    requests, responses = directories
    state = prepare_lead_fixture()
    response = responses / (state["task_id"] + ".json")
    proof = None
    error = None
    try:
        if response.is_symlink():
            raise ValueError("Browserbericht darf keine Verknüpfung sein")
        if response.exists():
            attributes = response.stat()
            if not response.is_file() or attributes.st_uid != current_app.config["MOCK_BROWSER_UID"] or attributes.st_mode & 0o007:
                raise ValueError("Browserbericht ist ungeschützt")
            if attributes.st_size > 4 * 1024 * 1024:
                raise ValueError("Browserbericht überschreitet das Größenlimit")
            proof = validate_lead_proof(json.loads(response.read_text()), state, job.id)
        elif datetime.now(UTC) < datetime.fromisoformat(state["expires_at"]):
            content = lead_browser_request(state)
            publish_browser_request(requests, state["task_id"], content)
            save_test_report({"status": "RUNNING", "checks": []})
            raise JobDeferred("ADMIN_LEAD_BROWSER_PENDING", 2)
        else:
            error = "LEAD_BROWSER_TIMEOUT"
    except JobDeferred:
        raise
    except Exception:
        error = "LEAD_BROWSER_PROOF_INVALID"
    checks = (
        [{"id": key, "name": lead_checks[key], "status": "PASSED", "duration_ms": None, "message": None} for key in proof["checks"]] if proof else []
    )
    passed = bool(proof and proof["status"] == "PASSED" and not error)
    customers = database.session.scalar(select(Customer.id).where(Customer.target_id.in_(state["targets"])))
    targets = list(database.session.scalars(select(Target).where(Target.id.in_(state["targets"]))))
    if passed and (customers or len(targets) != 2 or any(target.telephone_status != "REJECTED" or target.email_approved for target in targets)):
        passed, error = False, "LEAD_BUSINESS_STATE_INVALID"
    if passed:
        checks.append({"id": "no_customer", "name": "Ablehnung erzeugt keinen Kunden", "status": "PASSED", "duration_ms": None, "message": None})
    cleanup_or_wait(state)
    for directory in [requests, responses]:
        for suffix in [".json", ".pending", ".partial"]:
            path = directory / (state["task_id"] + suffix)
            if path.is_symlink() or path.exists() and path.stat().st_uid not in {os.geteuid(), current_app.config["MOCK_BROWSER_UID"]}:
                raise ValueError("Fremde Browserdatei darf nicht bereinigt werden")
            path.unlink(missing_ok=True)
    checks.append({"id": "cleanup", "name": "Eigene Testkontakte und Zugänge entfernt", "status": "PASSED", "duration_ms": None, "message": None})
    database.session.expire_all()
    job = database.session.get(Job, g.job_envelope["id"])
    status = "CANCELLED" if job.payload.get("cancel_requested") else "PASSED" if passed else "FAILED"
    save_test_report(
        {
            "status": status,
            "checks": checks,
            "completed_at": datetime.now(UTC).isoformat(),
            "images": proof["images"] if proof else [],
            "error": error or (proof["error"] if proof else "LEAD_BROWSER_FAILED") if not passed else None,
        }
    )
