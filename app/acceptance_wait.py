from sqlalchemy import select

from app.database import database
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.job_descriptions import failure_description
from app.models import Job


def await_acceptance_build(build):
    pipeline = (build.review or {}).get("pipeline", {})
    if pipeline.get("status") == "BLOCKED":
        raise JobActionRequired(pipeline.get("blocked_reason") or "Die Website-Pipeline benötigt eine Klärung.")
    job = database.session.scalar(
        select(Job)
        .where(
            Job.kind == "BUILD",
            Job.payload["build_id"].as_integer() == build.id,
        )
        .order_by(Job.status.in_(["PENDING", "RUNNING"]).desc(), Job.id.desc())
        .limit(1)
    )
    if job is None or job.status in {"FAILED", "DONE", "COMPLETED", "CANCELLED"}:
        reason = "Kein ausführbarer Website-Korrekturauftrag vorhanden."
        if job:
            reason = f"Korrekturauftrag #{job.id} ist {job.status}: {failure_description(job.last_error)}"
        build.review = {**build.review, "pipeline": {**pipeline, "status": "BLOCKED", "blocked_reason": reason}}
        database.session.commit()
        raise JobActionRequired(reason)
    raise JobDeferred("ACCEPTANCE_CORRECTION_PENDING", 10)
