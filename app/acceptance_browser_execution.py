from app.acceptance_correction import schedule_acceptance_correction
from app.acceptance_media_quality import rendered_media_evidence
from app.acceptance_preview import record_preview_check
from app.database import database
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.source_function_execution import run_source_function_checks
from app.website_pipeline_unavailable import blocked_pipeline, provider_failures
from app.website_validation import SiteValidationError


def run_browser_acceptance(payload, build, customer, publication, started):
    from app.website_preview import PreviewUnavailable, preview_state

    try:
        record_preview_check(build, "browser", publication, "RUNNING", {"viewports": [1440, 390]})
        if "pipeline" in build.review and build.review.get("source_function_policy") != 1:
            raise ValueError("Die Pipeline benötigt die vollständige automatische Originalfunktionsprüfung.")
        run_source_function_checks(build, customer, publication)
        proof = build.review.get("source_functions", {})
        record_preview_check(build, "browser", publication, "PASSED", {"pages": list(proof.get("pages", {})), "viewports": [1440, 390]})
        if "pipeline" in build.review:
            evidence = rendered_media_evidence(build, publication)
            record_preview_check(build, "media_quality", publication, "PASSED", evidence)
    except JobDeferred:
        preview_state(build, customer, {"status": "FUNCTIONS_PENDING", "started_at": started, "manual_review": "PENDING"})
        raise
    except SiteValidationError as error:
        record_preview_check(build, "browser", publication, "FAILED", error.feedback, error.feedback.get("issues"))
        if "pipeline" in build.review and any(issue.get("code", "").startswith("media-quality") for issue in error.feedback.get("issues", [])):
            record_preview_check(build, "media_quality", publication, "FAILED", error.feedback, error.feedback.get("issues"))
        if "pipeline" not in build.review:
            raise PreviewUnavailable(str(error.feedback)) from error
        schedule_acceptance_correction(payload)
        raise JobDeferred("ACCEPTANCE_CORRECTION_PENDING", 3) from error
    except provider_failures as error:
        if "pipeline" not in build.review:
            raise
        record_preview_check(build, "browser", publication, "FAILED", str(error))
        pipeline = blocked_pipeline(build.review, error)
        build.review = {**build.review, "pipeline": pipeline}
        database.session.commit()
        raise JobActionRequired(pipeline["blocked_reason"]) from error
    except (ValueError, KeyError, TypeError, OSError) as error:
        record_preview_check(build, "browser", publication, "FAILED", str(error))
        preview_state(build, customer, {"status": "FUNCTIONS_FAILED", "function_error": str(error)[:2000], "manual_review": "PENDING"})
        raise PreviewUnavailable(str(error)) from error
    if "pipeline" in build.review and any(entry["status"] == "FAILED" for entry in build.review["acceptance"]["checks"].values()):
        schedule_acceptance_correction(payload)
        raise JobDeferred("ACCEPTANCE_CORRECTION_PENDING", 3)
