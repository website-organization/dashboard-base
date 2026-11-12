import json
import os
import re
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

from flask import current_app

from app.admin_lead_labels import lead_checks
from app.admin_lead_steps import lead_result_checks, validate_lead_steps


def validate_lead_progress(value, state, identifier):
    fields = {"id", "jobId", "checkedAt", "checks", "steps", "active_step"}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Vollständiger Browserfortschritt erforderlich")
    if value["id"] != state["task_id"] or type(value["jobId"]) is not int or value["jobId"] != identifier:
        raise ValueError("Browserfortschritt gehört nicht zum eigenen Testlauf")
    checked, expiry = datetime.fromisoformat(value["checkedAt"]), datetime.fromisoformat(state["expires_at"])
    if not expiry - timedelta(minutes=5) <= checked <= min(expiry, datetime.now(UTC) + timedelta(seconds=5)):
        raise ValueError("Browserfortschritt hat einen ungültigen Zeitpunkt")
    validate_lead_steps({**value, "status": "RUNNING"})
    steps = value["steps"]
    expected = list(lead_checks)[len(steps)] if len(steps) < len(lead_checks) and not any(step["status"] == "FAILED" for step in steps) else None
    if value["active_step"] is not None and value["active_step"] != expected:
        raise ValueError("Aktueller Browserschritt widerspricht dem Ablauf")
    checks = lead_result_checks(value)
    for check in checks:
        if check["id"] == value["active_step"]:
            check.update(status="RUNNING", message=None)
    return checks


def lead_report_progress(job, report):
    state = job.payload.get("state")
    if job.status not in {"PENDING", "RUNNING"} or report.get("completed_at") or job.payload.get("pending_result") or not isinstance(state, dict):
        return report
    identifier = state.get("task_id")
    if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{32}", identifier):
        return report
    descriptor = None
    try:
        root = Path(current_app.config["MOCK_BROWSER_RESPONSES"])
        if root.is_symlink() or not root.is_dir() or root.stat().st_mode & 0o007:
            return report
        descriptor = os.open(root / (identifier + ".progress"), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        attributes = os.fstat(descriptor)
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != current_app.config["MOCK_BROWSER_UID"]:
            return report
        if attributes.st_mode & 0o007 or not 0 < attributes.st_size <= 8192:
            return report
        content = os.read(descriptor, 8193)
        if len(content) > 8192:
            return report
        checks = validate_lead_progress(json.loads(content), state, job.id)
        previous = [check for check in report.get("checks", []) if check["status"] in {"PASSED", "FAILED"}]
        if checks[: len(previous)] != previous:
            return report
        return {**report, "checks": checks}
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return report
    finally:
        if descriptor is not None:
            os.close(descriptor)
