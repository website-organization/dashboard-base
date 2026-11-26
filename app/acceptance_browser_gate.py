from app.acceptance_correction import schedule_acceptance_correction
from app.acceptance_report import acceptance_report
from app.job_deferred import JobDeferred


def require_browser_prerequisites(payload, build):
    if "pipeline" not in (build.review or {}):
        return
    report = acceptance_report(build.review)
    pending = report["checks"]["browser"]["waiting_for"]
    if not pending:
        return
    if any(report["checks"][name]["status"] == "FAILED" for name in pending):
        schedule_acceptance_correction(payload)
        raise JobDeferred("ACCEPTANCE_CORRECTION_PENDING", 3)
    raise JobDeferred("ACCEPTANCE_PREREQUISITES_PENDING", 3)
