import json
import re
import secrets
from datetime import UTC, datetime, timedelta

from flask import current_app
from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.interactive_content import interactive_content_checks
from app.job_deferred import JobDeferred
from app.mock_browser_failures import BrowserStepFailure, proof_failure_code, reject_browser_task
from app.mock_browser_files import browser_directories, publish_browser_request
from app.mock_browser_proof import browser_proof, expected_checks
from app.mock_preview_entry import mock_preview_token
from app.mock_run_state import owned_run_site
from app.mock_video_evidence import video_evidence_required
from app.models import MockBrowserTask


def run_browser_step(case_id, operation, version):
    if operation not in expected_checks or not isinstance(version, str) or not re.fullmatch(r"[1-9][0-9]*:[a-f0-9]{40}:[1-9][0-9]*", version):
        raise ValueError("Eindeutiger Browser-Testschritt erforderlich")
    requests, responses = browser_directories()
    case, run, _, customer = owned_run_site(case_id, locked=True)
    if not customer or run.status == "RESETTING":
        raise ValueError("Aktiver Kunde für Browserprüfung fehlt")
    video_required = video_evidence_required(run.report)
    task = database.session.scalar(
        select(MockBrowserTask).where(MockBrowserTask.case_id == case.id, MockBrowserTask.operation == operation, MockBrowserTask.version == version)
    )
    if task is None:
        task = MockBrowserTask(
            id=secrets.token_hex(16), case_id=case.id, operation=operation, version=version, expires_at=datetime.now(UTC) + timedelta(minutes=10)
        )
        database.session.add(task)
        check_job_lease(lock=True)
        database.session.commit()
    if task.status == "PASSED":
        return browser_proof(task.proof, task, run.id, video_required=video_required)
    if task.status == "FAILED":
        raise BrowserStepFailure((task.proof or {}).get("error"))
    response = responses / (task.id + ".json")
    if response.is_symlink():
        reject_browser_task(task, "BROWSER_PROOF_FILE_LINKED")
    if response.exists():
        attributes = response.stat()
        if (
            not response.is_file()
            or attributes.st_uid != current_app.config["MOCK_BROWSER_UID"]
            or attributes.st_size > 4 * 1024 * 1024
            or attributes.st_mode & 0o007
        ):
            reject_browser_task(task, "BROWSER_PROOF_FILE_INVALID")
        try:
            proof = browser_proof(json.loads(response.read_text()), task, run.id, video_required=video_required)
        except (ValueError, TypeError, OSError) as error:
            reject_browser_task(task, proof_failure_code(error))
        task.proof, task.status = proof, proof["status"]
        check_job_lease(lock=True)
        database.session.commit()
        (requests / (task.id + ".json")).unlink(missing_ok=True)
        if task.status != "PASSED":
            raise BrowserStepFailure(proof["error"])
        return proof
    if task.expires_at <= datetime.now(UTC):
        reject_browser_task(task, "BROWSER_TASK_EXPIRED")
    content = {
        "id": task.id,
        "runId": run.id,
        "caseId": case.id,
        "slug": case.slug,
        "operation": operation,
        "customerCode": customer.access_code,
        "reviewToken": mock_preview_token(task, run) if operation in {"preview", "review"} else None,
        "version": version,
        "expiresAt": task.expires_at.isoformat(),
    }
    if video_required:
        content["videoRequired"] = True
    if operation == "reply":
        content["replyTo"] = case.report["reply"]["request_id"]
    checks = interactive_content_checks(case, run, version, operation)
    if checks is not None:
        content["contentChecks"] = checks
    publish_browser_request(requests, task.id, content)
    database.session.rollback()
    raise JobDeferred("MOCK_BROWSER_PENDING", 2)
