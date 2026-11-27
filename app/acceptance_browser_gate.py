from app.acceptance_correction import schedule_acceptance_correction
from app.acceptance_preview import record_preview_check
from app.acceptance_report import acceptance_report
from app.job_deferred import JobDeferred


def require_browser_prerequisites(payload, build):
    if "pipeline" not in (build.review or {}):
        return
    report = acceptance_report(build.review)
    pending = report["checks"]["browser"]["waiting_for"]
    if not pending:
        return
    if any(report["checks"][name]["status"] in {"FAILED", "BLOCKED"} for name in pending):
        reason = "Prüfarbeitsartefakt nicht verfügbar: " + ", ".join(pending)
        for name in ("browser", "media_quality"):
            record_preview_check(build, name, None, "BLOCKED", {"execution": "NOT_EXECUTED", "reason": reason})
        schedule_acceptance_correction(payload)
        raise JobDeferred("ACCEPTANCE_CORRECTION_PENDING", 3)
    raise JobDeferred("ACCEPTANCE_PREREQUISITES_PENDING", 3)
