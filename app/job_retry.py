from flask import abort
from sqlalchemy import select

from app.acceptance_function_retry import function_retry_state
from app.database import database
from app.generation_scope import retryable_generation_failure
from app.models import JobLog, UpdateRequest, WebsiteBuild
from app.website_job_payload import valid_website_payload
from app.website_pipeline_retry import resume_pipeline_build


def build_retry_blocker(build):
    if build is None or build.status not in {"SOURCE_REVIEW", "VALIDATION_FAILED"}:
        return None
    if "pipeline" in (getattr(build, "review_summary", None) or {}).get("job_view", {}):
        return None
    review = build.review or {}
    if "pipeline" in review:
        return None
    if build.commit_sha or review.get("commit_sha"):
        return "Bereits veröffentlichte Build-Ergebnisse dürfen nicht verworfen werden"
    if build.status == "SOURCE_REVIEW" and "response" in review:
        return "Bereits erzeugte Build-Ergebnisse dürfen nicht als neue Quelle angefordert werden"
    candidate = "response" in review or retryable_generation_failure(review)
    if build.status == "VALIDATION_FAILED" and (not candidate or not isinstance(review.get("validation_error"), dict)):
        return "Gespeicherte Website und Prüfungsfehler fehlen für eine erneute Korrektur"
    return None


def prepare_build_retry(job):
    if job.kind == "PREVIEW" and isinstance(job.payload, dict) and type(job.payload.get("build_id")) is int:
        build = database.session.scalar(
            select(WebsiteBuild).where(WebsiteBuild.id == job.payload["build_id"]).with_for_update().execution_options(populate_existing=True)
        )
        if build:
            if resume_pipeline_build(build):
                from app.queue import enqueue

                number = build.review["pipeline"]["round"]
                enqueue("BUILD", f"acceptance-resume:{build.id}:{number}", {"build_id": build.id})
                database.session.add(JobLog(job_id=job.id, event="BUILD:PIPELINE_RESUME_REQUESTED"))
                return
            review = dict(build.review or {})
            review["preview"] = {key: value for key, value in review.get("preview", {}).items() if key != "started_at"}
            if review.get("pipeline", {}).get("status") == "BLOCKED":
                review["pipeline"] = {**review["pipeline"], "status": "RUNNING", "blocked_reason": None}
                review["round_findings"] = []
                review.update(function_retry_state(review))
            execution = review.get("function_execution", {})
            if "pipeline" in review and execution.get("last_failure"):
                review["function_execution"] = {
                    **execution,
                    "attempts": {key: count if key in execution.get("pages", {}) else 0 for key, count in execution.get("attempts", {}).items()},
                    "last_failure": None,
                    "failures": {},
                    "contract_findings": {},
                }
            build.review = review
            database.session.add(JobLog(job_id=job.id, event="PREVIEW:RETRY_REQUESTED"))
        return
    if job.kind not in {"BUILD", "UPDATE"} or not isinstance(job.payload, dict):
        return
    key = "update_request_id" if job.kind == "UPDATE" else "build_id"
    if not valid_website_payload(job.kind, job.payload):
        abort(409, "Auftrag hat keinen gültigen Website-Kontext")
    if job.kind == "UPDATE":
        request = database.session.scalar(
            select(UpdateRequest).where(UpdateRequest.id == job.payload[key]).with_for_update().execution_options(populate_existing=True)
        )
        if request is None:
            abort(409, "Änderungsauftrag fehlt")
        request.started_at, request.status, request.last_error = None, "PENDING", None
        database.session.add(JobLog(job_id=job.id, event="UPDATE:RETRY_REQUESTED"))
    query = select(WebsiteBuild).where(
        WebsiteBuild.update_request_id == job.payload[key] if job.kind == "UPDATE" else WebsiteBuild.id == job.payload[key]
    )
    build = database.session.scalar(query.with_for_update().execution_options(populate_existing=True))
    if job.payload.get("admin_change"):
        if build and (build.review or {}).get("lead_git", {}).get("before"):
            abort(409, "Adminänderungen bitte über Erneut versuchen in der betreffenden Phase neu starten.")
        return
    blocked = build_retry_blocker(build)
    if blocked:
        abort(409, blocked)
    if build and resume_pipeline_build(build):
        database.session.add(JobLog(job_id=job.id, event="BUILD:PIPELINE_RESUME_REQUESTED"))
        return
    if build is None or build.status not in {"SOURCE_REVIEW", "VALIDATION_FAILED"}:
        return
    review = dict(build.review or {})
    if build.status == "SOURCE_REVIEW":
        review = {key: value for key, value in review.items() if key not in {"source", "source_review"}}
        stage, event = "PENDING", "SOURCE_RELOAD_REQUESTED"
    else:
        review.update(repair_round=0, feedback=review["validation_error"], validation_error=None)
        review.update(generation_repair_round=0, generation_feedback=None)
        stage, event = "REPAIR_PENDING", "REPAIR_RETRY_REQUESTED"
    build.review = {**review, "stage": stage}
    build.status = stage
    database.session.add(JobLog(job_id=job.id, event=f"BUILD:{event}"))
