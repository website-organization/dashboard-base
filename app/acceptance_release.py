from app.acceptance_plan import bind_acceptance_artifact
from app.acceptance_report import acceptance_report, correction_feedback, digest, finish_check, prepare_check
from app.pipeline_round_actions import record_round_finding, round_failures
from app.technical_cleanup_gate import require_repository_cleanup
from app.website_validation import SiteValidationError


def check_release(progress, repository, commit, action):
    if progress.state.get("independent_website"):
        from app.website_project_publication import project_release

        return project_release(progress, repository, commit)
    require_repository_cleanup(progress, repository)
    if "acceptance" not in progress.state or progress.state.get("recovery"):
        return action()
    cached = repository.validated_release
    if cached and cached["identity"]["commit"] == commit:
        release = action()
        bind_acceptance_artifact(progress, repository)
        return release
    report, _ = prepare_check(progress.state, "selective_build", digest({"commit": commit}))
    report["checks"]["selective_build"]["status"] = "RUNNING"
    progress.save("ACCEPTANCE", acceptance=report)
    try:
        release = action()
        bind_acceptance_artifact(progress, repository)
    except round_failures as error:
        feedback = record_round_finding(progress, 4, "selective_build", error)
        report = finish_check(acceptance_report(progress.state), "selective_build", "FAILED", feedback, feedback)
        progress.save("ACCEPTANCE", acceptance=report)
        raise SiteValidationError(correction_feedback(progress.state)) from error
    report = finish_check(acceptance_report(progress.state), "selective_build", "PASSED", release)
    progress.save("ACCEPTANCE", acceptance=report)
    return release
