from flask import abort, g
from sqlalchemy import select, text

from app.build_progress import check_job_lease
from app.database import database
from app.models import Job, MockRun


def lock_test_start():
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751022)"))


def require_idle_test_runtime(sequence_id=None):
    sequences = select(Job.id).where(Job.kind == "E2E_SEQUENCE", Job.status.in_(["PENDING", "RUNNING"]))
    if sequence_id is not None:
        envelope = g.get("job_envelope")
        if type(sequence_id) is not int or not envelope or envelope["id"] != sequence_id or envelope["kind"] != "E2E_SEQUENCE":
            raise ValueError("E2E-Untertest erfordert den eigenen aktiven Auswahlauftrag")
        check_job_lease(lock=True)
        sequences = sequences.where(Job.id < sequence_id)
    active_job = select(Job.id).where(Job.kind == "ADMIN_TEST", Job.status.in_(["PENDING", "RUNNING"]))
    if (
        database.session.scalar(sequences.limit(1))
        or database.session.scalar(active_job.limit(1))
        or database.session.scalar(select(MockRun.id).where(MockRun.active_slot == 1).limit(1))
    ):
        abort(409, "Ein Test läuft oder wird noch bereinigt. Bitte auf dessen Abschluss warten.")
