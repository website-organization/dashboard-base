from app.acceptance_correction import schedule_acceptance_correction
from app.acceptance_media_quality import rendered_media_evidence
from app.acceptance_preview import record_preview_check
from app.build_progress import BuildProgress
from app.job_deferred import JobDeferred
from app.pipeline_round_actions import record_round_finding, round_failures
from app.pipeline_round_completion import finish_unavailable_checks
from app.source_function_execution import run_source_function_checks
from app.website_pipeline_unavailable import provider_failures
from app.website_validation import SiteValidationError


def run_browser_acceptance(payload, build, customer, publication, started, finalize=True):
    from app.website_preview import PreviewUnavailable, preview_state

    try:
        record_preview_check(build, "browser", publication, "RUNNING", {"viewports": [1440, 390]})
        run_source_function_checks(build, customer, publication)
        proof = build.review.get("source_functions", {})
        record_preview_check(build, "browser", publication, "PASSED", {"pages": list(proof.get("pages", {})), "viewports": [1440, 390]})
    except JobDeferred:
        preview_state(build, customer, {"status": "FUNCTIONS_PENDING", "started_at": started, "manual_review": "PENDING"})
        raise
    except (*round_failures, *provider_failures) as error:
        if "pipeline" in build.review:
            record_round_finding(BuildProgress(payload), 4, "browser_or_media", error)
        feedback = (
            error.feedback
            if isinstance(error, SiteValidationError)
            else {
                "issues": [
                    {"path": "Website", "code": "browser-failed", "message": str(error)[:4000]},
                ]
            }
        )
        record_preview_check(build, "browser", publication, "FAILED", feedback, feedback["issues"])
        if "pipeline" not in build.review:
            raise PreviewUnavailable(str(feedback)) from error
    if "pipeline" not in build.review:
        return
    try:
        evidence = rendered_media_evidence(build, publication)
        record_preview_check(build, "media_quality", publication, "PASSED", evidence)
    except (*round_failures, *provider_failures) as error:
        if "pipeline" in build.review:
            record_round_finding(BuildProgress(payload), 4, "browser_or_media", error)
        feedback = (
            error.feedback
            if isinstance(error, SiteValidationError)
            else {
                "issues": [
                    {"path": "Website", "code": "media-quality-proof-missing", "message": str(error)[:4000]},
                ]
            }
        )
        record_preview_check(build, "media_quality", publication, "FAILED", feedback, feedback["issues"])
    if not finalize:
        return
    progress = BuildProgress(payload)
    pending = [name for name, entry in progress.state["acceptance"]["checks"].items() if entry["status"] in {"PENDING", "RUNNING"}]
    finish_unavailable_checks(progress, pending, "Prüfpunkt blieb nach allen ausführbaren Prüfungen ohne vollständigen Nachweis")
    build.review = progress.state
    if any(entry["status"] != "PASSED" for entry in build.review["acceptance"]["checks"].values()):
        schedule_acceptance_correction(payload)
        raise JobDeferred("ACCEPTANCE_CORRECTION_PENDING", 3)


def check_busy_health_browser(payload, build, customer, publication, started):
    if "pipeline" in build.review:
        run_browser_acceptance(payload, build, customer, publication, started, finalize=False)
