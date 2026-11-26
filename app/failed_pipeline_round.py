from app.acceptance_report import correction_feedback, digest
from app.failed_round_checks import check_failed_round
from app.failed_round_plan import failed_round_plan


def review_failed_round(progress, workspace, repository, feedback):
    round_number = progress.state["pipeline"]["round"]
    if progress.state.get("failed_round_reviewed") == round_number:
        return feedback
    failed_round_plan(progress, workspace, feedback)
    check_failed_round(progress, workspace, repository)
    result = correction_feedback(progress.state)
    combined = {**feedback, "issues": [*feedback.get("issues", []), *result["issues"]], "checks": result["checks"]}
    unique = {}
    for issue in combined["issues"]:
        key = digest(issue)
        unique[key] = issue
    combined["issues"] = list(unique.values())
    progress.save("ROUND_CHECKS_COMPLETED", failed_round_reviewed=round_number, feedback=combined, validation_error=combined)
    return combined


def retry_round_state():
    return {"generation_repair_round": 0, "repair_round": 0, "generation_feedback": None}
