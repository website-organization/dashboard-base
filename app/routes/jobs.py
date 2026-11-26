from flask import Blueprint, abort, g, jsonify
from sqlalchemy import select

from app.access import require_role
from app.database import database
from app.domain_retry import prepare_domain_retry
from app.job_acceptance_report import job_acceptance_report
from app.job_build_progress import job_build_progress
from app.job_context import job_query, related_jobs
from app.job_history import requeue_job
from app.job_inventory import job_record, list_job_inventory, retry_blocked_reason
from app.job_retry import prepare_build_retry
from app.models import AuditLog, Job, JobAttempt, JobLog

jobs = Blueprint("jobs", __name__, url_prefix="/api")


@jobs.get("/jobs")
@require_role("ADMIN")
def list_jobs():
    return jsonify(list_job_inventory())


@jobs.get("/jobs/<int:job_id>")
@require_role("ADMIN")
def job_details(job_id):
    row = database.session.execute(job_query().where(Job.id == job_id)).one_or_none() if job_id <= 2147483647 else None
    if row is None:
        abort(404, "Auftrag fehlt")
    job, customer, _, _, build = row
    attempts = database.session.scalars(select(JobAttempt).where(JobAttempt.job_id == job_id).order_by(JobAttempt.number))
    return jsonify(
        job=job_record(row),
        attempts=[
            {
                "number": item.number,
                "started_at": item.started_at.isoformat(),
                "ended_at": item.ended_at.isoformat() if item.ended_at else None,
                "result": item.result,
                "error": item.error,
                "legacy": item.legacy,
            }
            for item in attempts
        ],
        workflow=[job_record(item) for item in database.session.execute(related_jobs(job, customer, build))],
        logs=log_records(job_id),
        build_progress=job_build_progress(job, build),
        acceptance_report=job_acceptance_report(build),
    )


@jobs.get("/jobs/<int:job_id>/logs")
@require_role("ADMIN")
def job_logs(job_id):
    if job_id > 2147483647 or database.session.get(Job, job_id) is None:
        abort(404, "Auftrag fehlt")
    return jsonify(log_records(job_id))


def log_records(job_id):
    records = database.session.scalars(select(JobLog).where(JobLog.job_id == job_id).order_by(JobLog.id))
    return [{"event": record.event, "created_at": record.created_at.isoformat()} for record in records]


@jobs.post("/jobs/<int:job_id>/retry")
@require_role("ADMIN")
def retry_job(job_id):
    job = database.session.scalar(select(Job).where(Job.id == job_id).with_for_update()) if job_id <= 2147483647 else None
    if job is None:
        abort(404, "Auftrag fehlt")
    blocked = retry_blocked_reason(job)
    if blocked:
        abort(409, blocked)
    prepare_build_retry(job)
    prepare_domain_retry(job)
    requeue_job(job)
    database.session.add(JobLog(job_id=job.id, event="RETRY_REQUESTED"))
    database.session.add(AuditLog(actor_id=g.user.id, action="RETRY_JOB", entity=str(job_id)))
    database.session.commit()
    return jsonify(job_record(database.session.execute(job_query().where(Job.id == job.id)).one()))
