from datetime import UTC, datetime

from flask import Blueprint, abort, g, jsonify
from sqlalchemy import select

from app.access import require_role
from app.database import database
from app.domain_retry import prepare_domain_retry
from app.job_retry import prepare_build_retry
from app.models import AuditLog, Job, JobLog

jobs = Blueprint("jobs", __name__, url_prefix="/api")


def job_record(job):
    return {"id": job.id, "kind": job.kind, "status": job.status, "attempts": job.attempts, "last_error": job.last_error}


@jobs.get("/jobs")
@require_role("ADMIN")
def list_jobs():
    records = database.session.scalars(select(Job).order_by(Job.id.desc()).limit(100)).all()
    return jsonify([job_record(job) for job in records])


@jobs.get("/jobs/<int:job_id>/logs")
@require_role("ADMIN")
def job_logs(job_id):
    if database.session.get(Job, job_id) is None:
        abort(404, "Auftrag fehlt")
    records = database.session.scalars(select(JobLog).where(JobLog.job_id == job_id).order_by(JobLog.id)).all()
    return jsonify([{"event": record.event, "created_at": record.created_at.isoformat()} for record in records])


@jobs.post("/jobs/<int:job_id>/retry")
@require_role("ADMIN")
def retry_job(job_id):
    job = database.session.scalar(select(Job).where(Job.id == job_id).with_for_update())
    if job is None:
        abort(404, "Auftrag fehlt")
    if job.status != "FAILED":
        abort(409, "Nur fehlgeschlagene Aufträge erneut starten")
    prepare_build_retry(job)
    prepare_domain_retry(job)
    job.status, job.attempts, job.last_error = "PENDING", 0, None
    job.available_at = datetime.now(UTC)
    job.lease_until, job.lease_token = None, None
    database.session.add(JobLog(job_id=job.id, event="RETRY_REQUESTED"))
    database.session.add(AuditLog(actor_id=g.user.id, action="RETRY_JOB", entity=str(job_id)))
    database.session.commit()
    return jsonify(job_record(job))
