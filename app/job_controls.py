from datetime import UTC, datetime

from flask import abort, g
from sqlalchemy import select

from app.database import database
from app.job_display_status import displayed_status
from app.job_history import cancel_job, end_attempt
from app.models import AuditLog, Job, JobLog
from app.technical_cleanup_pause import record_cleanup_control


def control_jobs(identifiers, action):
    records = list(
        database.session.scalars(
            select(Job).where(Job.id.in_(identifiers)).order_by(Job.id).with_for_update().execution_options(populate_existing=True)
        )
    )
    active = [job for job in records if job.status in {"PENDING", "RUNNING"}]
    if not active or action == "pause" and not any(displayed_status(job) == "RUNNING" for job in active):
        abort(409, "Dieser Auftrag kann derzeit nicht gesteuert werden.")
    if action == "resume" and not all(job.paused for job in active):
        abort(409, "Nur manuell pausierte Aufträge können fortgesetzt werden.")
    now = datetime.now(UTC)
    for job in records:
        if action == "cancel":
            cancel_job(job, "MANUAL_CANCEL")
            job.paused = False
            if job.kind in {"BUILD", "PREVIEW", "UPDATE"}:
                job.data_cleaned = False
        elif job in active:
            if action == "pause":
                record_cleanup_control(job, action, now)
                if job.status == "RUNNING":
                    end_attempt(job, "INTERRUPTED", "MANUAL_PAUSE", now)
                    job.attempts = max(0, job.attempts - 1)
                job.status, job.paused, job.wait_reason = "PENDING", True, "MANUAL_PAUSE"
                job.lease_token, job.lease_until, job.finished_at = None, None, None
                job.queued_at = now
            else:
                record_cleanup_control(job, action, now)
                job.paused, job.wait_reason, job.available_at = False, None, now
        database.session.add(JobLog(job_id=job.id, event="MANUAL_" + action.upper()))
    database.session.add(AuditLog(actor_id=g.user.id, action="JOB_" + action.upper(), entity=str(min(identifiers))))
    database.session.commit()
