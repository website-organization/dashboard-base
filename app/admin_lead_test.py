import json
from datetime import UTC, datetime
from time import perf_counter

from flask import current_app, g
from sqlalchemy import select

from app.admin_lead_fixture import lead_browser_request, prepare_lead_fixture
from app.admin_lead_proof import validate_lead_proof
from app.admin_lead_recovery import finish_lead_result, lead_browser_directories
from app.admin_lead_steps import lead_result_checks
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
    if job.payload.get("pending_result"):
        finish_lead_result(state, requests, job.payload["pending_result"])
        return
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
    checks = lead_result_checks(proof)
    passed = bool(proof and proof["status"] == "PASSED" and not error)
    business_checked = passed
    started = perf_counter()
    customers = database.session.scalar(select(Customer.id).where(Customer.target_id.in_(state["targets"])))
    targets = list(database.session.scalars(select(Target).where(Target.id.in_(state["targets"]))))
    if passed and (customers or len(targets) != 2 or any(target.telephone_status != "REJECTED" or target.email_approved for target in targets)):
        passed, error = False, "LEAD_BUSINESS_STATE_INVALID"
    checks.append(
        {
            "id": "no_customer",
            "name": "Ablehnung erzeugt keinen Kunden",
            "status": "PASSED" if passed else "FAILED" if business_checked else "SKIPPED",
            "duration_ms": round((perf_counter() - started) * 1000) if business_checked else None,
            "message": None if passed else "LEAD_BUSINESS_STATE_INVALID" if business_checked else "Vorausgehender Ablauf nicht bestanden.",
        }
    )
    result = {
        "status": "PASSED" if passed else "FAILED",
        "checks": checks,
        "images": proof["images"] if proof else [],
        "software_versions": proof.get("software_versions", []) if proof else [],
        "error": error or (proof["error"] if proof else "LEAD_BROWSER_FAILED") if not passed else None,
    }
    check_job_lease(lock=True)
    job = database.session.get(Job, g.job_envelope["id"])
    job.payload = {**job.payload, "pending_result": result}
    database.session.commit()
    finish_lead_result(state, requests, result)
