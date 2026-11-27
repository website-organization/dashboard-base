from app.pipeline_round_actions import record_round_finding
from app.pipeline_round_completion import completed_round_feedback, finish_unavailable_checks
from app.website_validation import SiteValidationError


def review_failed_round(progress, workspace, repository, feedback):
    record_round_finding(progress, 4, feedback.get("step", "execution"), SiteValidationError(feedback))
    names = ("selective_build", "publication", "reachability", "preview_protection", "browser", "media_quality")
    finish_unavailable_checks(progress, names, "Buildversuch fehlgeschlagen: " + str(feedback.get("step", "execution")))
    return completed_round_feedback(progress)


def retry_round_state():
    return {"generation_repair_round": 0, "repair_round": 0, "generation_feedback": None, "round_actions_started": None}
