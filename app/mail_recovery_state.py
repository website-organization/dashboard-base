from datetime import UTC, datetime

from flask import abort, current_app, g
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import select

from app.database import database
from app.job_history import end_attempt, requeue_job
from app.models import AuditLog, Job, JobLog


def delivery_payload(delivery):
    return (
        {"template": "PREVIEW", "customer_id": delivery.customer_id}
        if delivery.template == "PREVIEW"
        else {"template": "INVOICE", "invoice_id": delivery.context["invoice_id"]}
    )


def recovery_jobs(delivery):
    jobs = list(database.session.scalars(select(Job).where(Job.kind == "MAIL", Job.payload == delivery_payload(delivery)).with_for_update()))
    if any(job.status == "RUNNING" and job.lease_until and job.lease_until > datetime.now(UTC) for job in jobs):
        abort(409, "Der Versandauftrag wird noch bearbeitet")
    return jobs


def finish_recovery(jobs, status, delivery):
    for job in jobs:
        if job.status == "DONE":
            continue
        if status == "PENDING":
            requeue_job(job)
        else:
            end_attempt(job, "DONE")
            job.status, job.last_error, job.lease_until, job.lease_token = status, None, None, None
            job.finished_at = datetime.now(UTC)
        database.session.add(JobLog(job_id=job.id, event="MAIL:RECONCILED" if status == "DONE" else "MAIL:RESUME_CONFIRMED"))
    action = "MAIL_RECONCILED" if status == "DONE" else "MAIL_RESUME_CONFIRMED"
    database.session.add(AuditLog(actor_id=g.user.id, action=action, entity=str(delivery.id)))


def recovery_snapshot(delivery):
    return {
        "actor": g.user.id,
        "delivery": delivery.id,
        "message": delivery.message_id,
        "draft": delivery.provider_draft_id,
        "sha256": delivery.content_sha256,
        "attempted_at": delivery.attempted_at.isoformat() if delivery.attempted_at else None,
    }


def recovery_serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="mail-delivery-recovery-v1")


def verify_recovery_token(delivery, token):
    if not isinstance(token, str) or not 1 <= len(token) <= 2000:
        abort(400, "Gültige vorherige Versandprüfung erforderlich")
    try:
        value = recovery_serializer().loads(token, max_age=300)
    except BadSignature:
        abort(409, "Versandprüfung ist ungültig oder abgelaufen; erneut prüfen")
    if value != recovery_snapshot(delivery):
        abort(409, "Versandzustand oder Bearbeiter hat sich geändert; erneut prüfen")
