from copy import deepcopy

from sqlalchemy import select

from app.database import database
from app.models import Job, JobAttempt


def stopped_activity(value):
    job = database.session.get(Job, value.get("job_id")) if value.get("job_id") else None
    if job is None:
        return None, None
    attempt = database.session.scalar(select(JobAttempt).where(JobAttempt.job_id == job.id, JobAttempt.number == value.get("run_sequence")))
    ended = attempt.ended_at if attempt else None
    if ended is None and job.status != "RUNNING":
        ended = job.finished_at or job.queued_at
    if ended is None:
        return None, None
    return "PAUSED" if job.paused else "INTERRUPTED", ended.isoformat()


def public_scope_activity(value):
    scope = deepcopy(value)
    if scope.get("status") == "RUNNING":
        status, ended = stopped_activity(scope)
        if status:
            scope.update(status=status, finished_at=ended, step="Manuell pausiert" if status == "PAUSED" else "Verarbeitung unterbrochen")
    for call in scope.get("model_calls", []):
        if call["status"] == "RUNNING":
            status, ended = stopped_activity(call)
            if status:
                call.update(status="INTERRUPTED", finished_at=ended, error="Modellauftrag wurde angehalten.")
        call.pop("job_id", None)
        call.pop("run_sequence", None)
    return scope
