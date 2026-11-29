from datetime import UTC, datetime

from sqlalchemy import select

from app.database import database
from app.interactive_definition import interactive_control, interactive_terminal
from app.job_history import requeue_job
from app.models import Job, JobLog, MockRun
from app.queue import enqueue


def schedule_mock_recovery():
    run = database.session.scalar(select(MockRun).where(MockRun.active_slot == 1).with_for_update(skip_locked=True))
    if run is None:
        database.session.rollback()
        return
    control = interactive_control(run.report)
    if control and control["status"] in interactive_terminal and run.status != "RESETTING":
        database.session.rollback()
        return
    key = "mock-run:" + run.id
    job = database.session.scalar(select(Job).where(Job.deduplication_key == key).with_for_update(skip_locked=True))
    if job and (job.kind != "MOCK_RUN" or job.payload != {"run_id": run.id}):
        raise ValueError("Wiederherstellung darf keinen fremden Auftrag übernehmen")
    if job and (job.status in {"PENDING", "RUNNING"} or job.status == "CANCELLED" and job.last_error == "MANUAL_CANCEL"):
        database.session.rollback()
        return
    if job is None and database.session.scalar(select(Job.id).where(Job.deduplication_key == key)):
        database.session.rollback()
        return
    if not control:
        run.status, run.stage = "RESETTING", "RESETTING"
        run.error = run.error or "WORKER_INTERRUPTED"
    run.updated_at = datetime.now(UTC)
    if job is None:
        enqueue("MOCK_RUN", key, {"run_id": run.id})
    else:
        requeue_job(job)
        database.session.add(JobLog(job_id=job.id, event="MOCK_RESET_RECOVERED"))
    database.session.commit()
