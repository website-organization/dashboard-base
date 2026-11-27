from app.acceptance_correction import schedule_acceptance_correction
from app.acceptance_preview import record_preview_check
from app.build_progress import BuildProgress
from app.job_deferred import JobDeferred
from app.pipeline_round_completion import finish_unavailable_checks


def defer_preview_correction(payload, build, check, reason):
    from app.website_preview import PreviewUnavailable

    if "pipeline" not in build.review:
        raise PreviewUnavailable(reason)
    publication = build.review.get("validated_release") or {}
    if build.review.get("acceptance", {}).get("checks", {}).get(check, {}).get("status") != "FAILED":
        record_preview_check(build, check, publication, "FAILED", reason)
    progress = BuildProgress(payload)
    names = [name for name, entry in progress.state["acceptance"]["checks"].items() if entry["status"] in {"PENDING", "RUNNING"}]
    finish_unavailable_checks(progress, names, reason)
    schedule_acceptance_correction(payload)
    raise JobDeferred("ACCEPTANCE_CORRECTION_PENDING", 3)
