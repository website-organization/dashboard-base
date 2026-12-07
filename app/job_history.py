from datetime import UTC, datetime

from sqlalchemy import select

from app.database import database
from app.models import JobAttempt, JobLog


def legacy_completion(record):
    logs = database.session.scalars(select(JobLog).where(JobLog.job_id == record.job_id, JobLog.created_at >= record.started_at).order_by(JobLog.id))
    started = False
    for log in logs:
        kind, _, error = log.event.partition(":")
        if kind == "STARTED":
            if started:
                return None
            started = True
        elif started and kind in {"DONE", "COMPLETED", "FAILED", "CANCELLED", "PENDING", "DEFERRED"}:
            return log.created_at, "FAILED" if kind == "PENDING" else kind, error or None
    return None


def end_attempt(job, result, error=None, now=None):
    record = database.session.scalar(
        select(JobAttempt).where(JobAttempt.job_id == job.id, JobAttempt.number == job.run_sequence, JobAttempt.result == "RUNNING").with_for_update()
    )
    if record is not None and record.ended_at is None:
        if record.legacy:
            completion = legacy_completion(record)
            if completion:
                record.ended_at, record.result, record.error = completion
                return
            if job.status != "RUNNING":
                record.result, record.error = "UNKNOWN", job.last_error
                return
        record.ended_at, record.result, record.error = now or datetime.now(UTC), result, error


def start_attempt(job, now):
    end_attempt(job, "INTERRUPTED", "LEASE_EXPIRED", now)
    job.run_sequence += 1
    job.started_at, job.finished_at, job.wait_reason = now, None, None
    database.session.add(JobAttempt(job_id=job.id, number=job.run_sequence, started_at=now, result="RUNNING"))


def requeue_job(job, now=None):
    now = now or datetime.now(UTC)
    end_attempt(job, "INTERRUPTED", job.last_error, now)
    job.status, job.attempts, job.last_error = "PENDING", 0, None
    job.available_at, job.queued_at = now, now
    job.lease_until, job.lease_token, job.started_at, job.finished_at, job.wait_reason = None, None, None, None, None


def cancel_job(job, reason):
    now = datetime.now(UTC)
    end_attempt(job, "CANCELLED", reason, now)
    job.status, job.last_error, job.finished_at = "CANCELLED", reason, now
    job.lease_until, job.lease_token, job.wait_reason = None, None, None
