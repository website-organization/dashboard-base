from app.acceptance_report import correction_feedback
from app.website_pipeline_state import next_pipeline_round


def resume_pipeline_build(build):
    review = dict(build.review or {})
    if "pipeline" not in review or build.status not in {"SOURCE_REVIEW", "VALIDATION_FAILED", "ACCEPTANCE_BLOCKED"}:
        return False
    feedback = correction_feedback(review)
    if not feedback["issues"]:
        feedback = {"step": "resume", "issues": [{"path": "Website", "code": "resume-after-blocker", "message": review.get("source_review")}]}
    previous = {**review, "pipeline": {**review["pipeline"], "failure_signature": None}}
    pipeline = next_pipeline_round(previous, feedback)
    build.status = "REPAIR_PENDING"
    build.review = {
        **review,
        "pipeline": pipeline,
        "stage": "REPAIR_PENDING",
        "repair_round": 0,
        "feedback": review.get("feedback"),
        "validation_error": None,
    }
    return True
