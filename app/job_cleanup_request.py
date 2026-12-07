from flask import abort, g
from sqlalchemy import select

from app.database import database
from app.models import AuditLog, Job, JobLog


def cleanup_pending(job):
    if job.wait_reason == "DELETE_REQUESTED":
        return True
    return job.data_cleaned is False and (
        job.wait_reason == "CLEANUP_REQUESTED"
        or job.status == "CANCELLED"
        and job.last_error == "MANUAL_CANCEL"
        and job.wait_reason != "CLEANUP_FAILED"
    )


def can_cleanup(job):
    return (
        job.wait_reason not in {"DELETE_REQUESTED", "DELETE_FAILED"}
        and job.kind in {"BUILD", "PREVIEW", "UPDATE"}
        and job.status in {"FAILED", "COMPLETED", "CANCELLED"}
        and job.data_cleaned is not True
        and not cleanup_pending(job)
    )


def request_job_cleanup(identifiers):
    records = list(database.session.scalars(select(Job).where(Job.id.in_(identifiers)).order_by(Job.id).with_for_update()))
    if not records or any(job.status in {"PENDING", "RUNNING"} for job in records):
        abort(409, "Laufende Aufträge können nicht bereinigt werden")
    selected = [job for job in records if can_cleanup(job)]
    if not selected:
        abort(409, "Für diesen Auftrag ist keine Datenbereinigung verfügbar")
    for job in selected:
        job.data_cleaned = False
        job.wait_reason = "CLEANUP_REQUESTED"
        database.session.add(JobLog(job_id=job.id, event="CLEANUP_REQUESTED"))
    database.session.add(AuditLog(actor_id=g.user.id, action="CLEANUP_JOB", entity=str(min(identifiers))))
    database.session.commit()
