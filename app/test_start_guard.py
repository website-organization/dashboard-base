from flask import abort
from sqlalchemy import select, text

from app.database import database
from app.models import Job, MockRun


def lock_test_start():
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751022)"))


def require_idle_test_runtime():
    active_job = select(Job.id).where(Job.kind == "ADMIN_TEST", Job.status.in_(["PENDING", "RUNNING"]))
    if database.session.scalar(active_job.limit(1)) or database.session.scalar(select(MockRun.id).where(MockRun.active_slot == 1).limit(1)):
        abort(409, "Ein Test läuft oder wird noch bereinigt. Bitte auf dessen Abschluss warten.")
