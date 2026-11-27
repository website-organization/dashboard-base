import secrets
from copy import deepcopy

from app.acceptance_function_retry import function_retry_state
from app.acceptance_report import acceptance_report, correction_feedback, invalidate_checks
from app.build_progress import BuildProgress
from app.database import database
from app.models import Customer, WebsiteBuild
from app.queue import enqueue
from app.website_pipeline_state import next_pipeline_round


def schedule_acceptance_correction(payload):
    progress = BuildProgress(payload)
    feedback = correction_feedback(progress.state)
    feedback["issues"].extend(issue for entry in progress.state.get("round_findings", []) for issue in entry["feedback"].get("issues", []))
    completed_round = progress.state["pipeline"]["round"]
    pipeline = next_pipeline_round(progress.state, feedback)
    report = acceptance_report(progress.state)
    report["history"].append({"round": completed_round, "checks": deepcopy(report["checks"]), "plan": report.get("plan")})
    report = acceptance_report({"acceptance": report})
    report["round"] = completed_round
    invalidate_checks(report, "selective_build")
    progress.save(
        "REPAIR_PENDING",
        acceptance=report,
        pipeline=pipeline,
        feedback=feedback,
        validation_error=feedback,
        token=secrets.token_hex(16),
        commit_sha=None,
        source_tree=None,
        base_fingerprint=None,
        repair_round=0,
        round_actions_started=None,
        preview={},
        manual_approval=None,
        **function_retry_state(progress.state),
    )
    build = database.session.get(WebsiteBuild, progress.build_id)
    build.commit_sha = None
    customer = database.session.get(Customer, build.customer_id)
    customer.preview_status = "PENDING"
    enqueue("BUILD", f"acceptance-correction:{build.id}:{pipeline['round']}", {"build_id": build.id})
    database.session.commit()
