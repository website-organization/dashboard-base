import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from app.database import database
from app.job_action_required import JobActionRequired
from app.job_completed import JobCompletedWithFindings
from app.job_history import end_attempt, requeue_job, start_attempt
from app.models import Job, JobLog

kinds = {
    "ADMIN_TEST",
    "E2E_SEQUENCE",
    "WEBSITE_HEALTH",
    "MOCK_RUN",
    "BUILD",
    "PREVIEW",
    "MAIL",
    "MAIL_SYNC",
    "MAIL_RECEIVE",
    "INVOICE",
    "BANK_SYNC",
    "PAYMENT_MATCH",
    "PUBLISH",
    "UPDATE",
    "DEMO_CLEANUP",
    "HOSTING_SYNC",
    "SYSTEM_MAIL",
    "WEBSITE_FORM_MAIL",
}


def enqueue(kind, key, payload):
    if kind not in kinds:
        raise ValueError("Unbekannte Auftragsart")
    statement = insert(Job).values(
        kind=kind, deduplication_key=key, payload=payload, data_cleaned=False if kind in {"BUILD", "PREVIEW", "UPDATE"} else None
    )
    database.session.execute(statement.on_conflict_do_nothing(index_elements=["deduplication_key"]))
    return database.session.scalar(select(Job.id).where(Job.deduplication_key == key))


def enqueue_build_preview(build_id):
    from app.website_job import current_build_job

    if identifier := current_build_job(build_id):
        return identifier
    identifier = enqueue("PREVIEW", f"preview-build:{build_id}", {"build_id": build_id})
    job = database.session.scalar(select(Job).where(Job.id == identifier).with_for_update().execution_options(populate_existing=True))
    if job.status == "FAILED":
        requeue_job(job)
        database.session.add(JobLog(job_id=job.id, event="PREVIEW:BUILD_RESUMED"))
    return identifier


def claim():
    now = datetime.now(UTC)
    eligible = or_(and_(Job.status == "PENDING", Job.available_at <= now), and_(Job.status == "RUNNING", Job.lease_until < now))
    job = database.session.scalar(select(Job).where(eligible, Job.paused.is_(False)).order_by(Job.id).with_for_update(skip_locked=True).limit(1))
    if not job:
        database.session.rollback()
        return None
    if job.attempts >= 5:
        end_attempt(job, "INTERRUPTED", "LEASE_EXPIRED", now)
        job.status = "FAILED"
        job.finished_at = now
        job.lease_until, job.lease_token, job.wait_reason = None, None, None
        job.last_error = "Versuchslimit nach abgelaufener Lease"
        database.session.add(JobLog(job_id=job.id, event="FAILED:LEASE_EXPIRED"))
        database.session.commit()
        return None
    job.status = "RUNNING"
    start_attempt(job, now)
    job.attempts += 1
    job.lease_token = secrets.token_hex(16)
    job.lease_until = now + timedelta(seconds=120)
    database.session.add(JobLog(job_id=job.id, event=f"STARTED:{job.attempts}"))
    envelope = {"id": job.id, "kind": job.kind, "payload": job.payload, "token": job.lease_token}
    database.session.commit()
    return envelope


def heartbeat(envelope):
    result = database.session.execute(
        update(Job)
        .where(Job.id == envelope["id"], Job.lease_token == envelope["token"], Job.status == "RUNNING")
        .values(lease_until=datetime.now(UTC) + timedelta(seconds=120))
    )
    database.session.commit()
    return result.rowcount == 1


def finish(envelope, error=None):
    database.session.rollback()
    job = database.session.scalar(
        select(Job).where(Job.id == envelope["id"], Job.lease_token == envelope["token"], Job.status == "RUNNING").with_for_update()
    )
    if not job:
        return
    if isinstance(error, JobCompletedWithFindings):
        job.status, job.last_error = "COMPLETED", None
    elif error is None:
        job.status, job.last_error = "DONE", None
    else:
        job.status = "FAILED" if job.attempts >= 5 or isinstance(error, JobActionRequired) else "PENDING"
        job.last_error = type(error).__name__
        job.available_at = datetime.now(UTC) + timedelta(seconds=min(300, 4**job.attempts))
    job.lease_until, job.lease_token = None, None
    now = datetime.now(UTC)
    end_attempt(job, "COMPLETED" if job.status == "COMPLETED" else "FAILED" if error else "DONE", job.last_error, now)
    job.finished_at = now if job.status in {"DONE", "COMPLETED", "FAILED"} else None
    job.queued_at = now if job.status == "PENDING" else job.queued_at
    job.wait_reason = job.last_error if job.status == "PENDING" else None
    database.session.add(JobLog(job_id=job.id, event=job.status + (f":{job.last_error}" if job.last_error else "")))
    database.session.commit()


def defer_job(envelope, deferred):
    database.session.rollback()
    job = database.session.scalar(
        select(Job).where(Job.id == envelope["id"], Job.lease_token == envelope["token"], Job.status == "RUNNING").with_for_update()
    )
    if job is None:
        return
    job.status, job.last_error = "PENDING", None
    end_attempt(job, "DEFERRED", deferred.reason)
    job.queued_at, job.wait_reason = datetime.now(UTC), deferred.reason
    job.attempts = max(0, job.attempts - 1)
    job.available_at = datetime.now(UTC) + timedelta(seconds=deferred.delay)
    job.lease_until, job.lease_token = None, None
    database.session.add(JobLog(job_id=job.id, event="DEFERRED:" + deferred.reason))
    database.session.commit()
