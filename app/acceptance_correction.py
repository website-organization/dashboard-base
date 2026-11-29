import secrets
from copy import deepcopy

from app.acceptance_function_retry import function_retry_state
from app.acceptance_report import acceptance_report, invalidate_checks
from app.build_progress import BuildProgress
from app.database import database
from app.models import Customer, WebsiteBuild
from app.pipeline_round_completion import completed_round_feedback
from app.queue import enqueue
from app.website_job import current_build_job
from app.website_pipeline_state import next_pipeline_round


def schedule_acceptance_correction(payload):
    progress = BuildProgress(payload)
    feedback = completed_round_feedback(progress)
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
        expected_repository_fingerprint=None,
        expected_repository_tree=progress.state.get("source_tree") or progress.state.get("repository_source_tree"),
        commit_sha=None,
        source_tree=None,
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
    if current_build_job(build.id) is None:
        enqueue("BUILD", f"acceptance-correction:{build.id}:{pipeline['round']}", {"build_id": build.id})
    database.session.commit()
