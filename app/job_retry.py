from flask import abort
from sqlalchemy import select

from app.database import database
from app.models import JobLog, WebsiteBuild


def prepare_build_retry(job):
    if job.kind == "PREVIEW" and isinstance(job.payload, dict) and type(job.payload.get("build_id")) is int:
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.id == job.payload["build_id"]).with_for_update())
        if build:
            review = dict(build.review or {})
            review["preview"] = {key: value for key, value in review.get("preview", {}).items() if key != "started_at"}
            build.review = review
            database.session.add(JobLog(job_id=job.id, event="PREVIEW:RETRY_REQUESTED"))
        return
    if job.kind != "BUILD" or not isinstance(job.payload, dict) or type(job.payload.get("build_id")) is not int:
        return
    build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.id == job.payload["build_id"]).with_for_update())
    if build is None or build.status not in {"SOURCE_REVIEW", "VALIDATION_FAILED"}:
        return
    review = dict(build.review or {})
    if build.commit_sha or review.get("commit_sha"):
        abort(409, "Bereits veröffentlichte Build-Ergebnisse dürfen nicht verworfen werden")
    if build.status == "SOURCE_REVIEW":
        if "response" in review:
            abort(409, "Bereits erzeugte Build-Ergebnisse dürfen nicht als neue Quelle angefordert werden")
        review = {key: value for key, value in review.items() if key not in {"source", "source_review"}}
        stage, event = "PENDING", "SOURCE_RELOAD_REQUESTED"
    else:
        if "response" not in review or not isinstance(review.get("validation_error"), dict):
            abort(409, "Gespeicherte Website und Prüfungsfehler fehlen für eine erneute Korrektur")
        review.update(repair_round=0, feedback=review["validation_error"], validation_error=None)
        stage, event = "REPAIR_PENDING", "REPAIR_RETRY_REQUESTED"
    build.review = {**review, "stage": stage}
    build.status = stage
    database.session.add(JobLog(job_id=job.id, event=f"BUILD:{event}"))
