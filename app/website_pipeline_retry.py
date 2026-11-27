import secrets

from app.acceptance_function_retry import function_retry_state
from app.acceptance_report import correction_feedback
from app.website_pipeline_state import next_pipeline_round


def resume_pipeline_build(build):
    review = dict(build.review or {})
    if "pipeline" not in review or (
        review["pipeline"].get("status") != "BLOCKED" and build.status not in {"SOURCE_REVIEW", "VALIDATION_FAILED", "ACCEPTANCE_BLOCKED"}
    ):
        return False
    feedback = correction_feedback(review)
    for finding in review.get("round_findings", []):
        if not finding.get("resolved_by"):
            feedback["issues"].extend(issue for issue in finding["feedback"].get("issues", []) if issue not in feedback["issues"])
    if not feedback["issues"]:
        feedback = {"step": "resume", "issues": [{"path": "Website", "code": "resume-after-blocker", "message": review.get("source_review")}]}
    previous = {**review, "pipeline": {**review["pipeline"], "failure_signature": None}}
    pipeline = next_pipeline_round(previous, feedback)
    build.status = "REPAIR_PENDING"
    build.commit_sha = None
    build.review = {
        **review,
        "pipeline": pipeline,
        "token": secrets.token_hex(16),
        "commit_sha": None,
        "source_tree": None,
        "expected_repository_fingerprint": None,
        "expected_repository_tree": review.get("source_tree") or review.get("repository_source_tree"),
        "stage": "REPAIR_PENDING",
        "repair_round": 0,
        "feedback": feedback,
        "validation_error": None,
        "round_findings": [],
        "round_actions_started": None,
        **function_retry_state(review),
    }
    return True
