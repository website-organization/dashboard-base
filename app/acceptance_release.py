from app.acceptance_release_plan import prepare_release_plan
from app.acceptance_report import acceptance_report, correction_feedback, digest, finish_check, prepare_check
from app.website_validation import SiteValidationError


def check_release(progress, repository, commit, action):
    if "acceptance" not in progress.state:
        return action()
    fingerprint = digest({"commit": commit})
    report, _ = prepare_check(progress.state, "selective_build", fingerprint)
    if any(report["checks"][key]["status"] != "PASSED" for key in report["checks"]["selective_build"]["dependencies"]):
        progress.save("ACCEPTANCE", acceptance=report)
        raise SiteValidationError(correction_feedback(progress.state))
    report["checks"]["selective_build"]["status"] = "RUNNING"
    progress.save("ACCEPTANCE", acceptance=report)
    try:
        release = action()
    except SiteValidationError as error:
        progress.save("ACCEPTANCE", acceptance=finish_check(report, "selective_build", "FAILED", error.feedback, error.feedback))
        raise SiteValidationError(correction_feedback(progress.state)) from error
    report = finish_check(acceptance_report(progress.state), "selective_build", "PASSED", release)
    progress.save("ACCEPTANCE", acceptance=report)
    prepare_release_plan(progress, repository)
    return release
