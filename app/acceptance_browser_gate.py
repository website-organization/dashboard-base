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
        from app.preview_check_failure import defer_preview_correction

        defer_preview_correction(payload, build, pending[0], "Prüfarbeitsartefakt nicht verfügbar: " + ", ".join(pending))
    raise JobDeferred("ACCEPTANCE_PREREQUISITES_PENDING", 3)
