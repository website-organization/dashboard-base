from flask import abort
from sqlalchemy import select

from app.build_progress import BuildAlreadyRunning
from app.database import database
from app.job_cleanup import cleanup_build
from app.job_history import cancel_job
from app.models import AuditLog, Job, JobLog, WebsiteBuild
from app.queue import enqueue
from app.runner_commands import RunnerCommandError
from app.website_publication import PublicationUnavailable


def cancelled_demo_jobs(build):
    if build is None or build.update_request_id is not None:
        return []
    return list(
        database.session.scalars(
            select(Job)
            .where(Job.kind.in_(["BUILD", "PREVIEW"]), Job.payload["build_id"].astext == str(build.id))
            .order_by(Job.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )


def restart_cancelled_demo(customer, build, actor_id):
    jobs = cancelled_demo_jobs(build)
    if not any(job.status == "CANCELLED" or job.status == "FAILED" and job.data_cleaned is True for job in jobs):
        return False
    try:
        cleanup_build(build)
    except BuildAlreadyRunning:
        abort(409, "Der Abbruch wird noch abgeschlossen. Bitte kurz warten und erneut starten.")
    except (OSError, ValueError, RunnerCommandError, PublicationUnavailable):
        abort(409, "Die Arbeitsdaten konnten noch nicht bereinigt werden. Bitte den technischen Verlauf prüfen.")
    key = "initial-build:" + customer.id
    for job in jobs:
        if job.status in {"PENDING", "RUNNING"}:
            cancel_job(job, "MANUAL_CANCEL")
        if job.deduplication_key == key:
            job.deduplication_key = "cancelled-initial-build:" + str(job.id)
        job.data_cleaned = True
    fresh = WebsiteBuild(customer_id=customer.id)
    database.session.add(fresh)
    database.session.flush()
    identifier = enqueue("BUILD", key, {"build_id": fresh.id})
    customer.preview_status = "PENDING"
    database.session.add(JobLog(job_id=identifier, event="ADMIN_DEMO_STARTED"))
    database.session.add(AuditLog(actor_id=actor_id, action="RESTART_DEMO_BUILD", entity=str(fresh.id)))
    database.session.commit()
    return True
