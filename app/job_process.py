import subprocess
import time

from flask import g, has_app_context
from sqlalchemy import select


def check_process_job():
    if not has_app_context():
        return
    envelope = g.get("job_envelope")
    if envelope is None:
        observer = g.get("technical_cleanup_observer")
        if observer:
            observer()
        return
    from app.build_progress import JobLeaseLost
    from app.database import database
    from app.models import Job

    with database.engine.connect() as connection:
        valid = connection.scalar(select(Job.id).where(Job.id == envelope["id"], Job.status == "RUNNING", Job.lease_token == envelope["token"]))
    if not valid:
        raise JobLeaseLost("Auftrag wurde pausiert oder abgebrochen.")
    if observer := g.get("technical_cleanup_observer"):
        observer()


def wait_job_process(process, timeout, payload=None):
    deadline = time.monotonic() + timeout
    first = True
    while True:
        check_process_job()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(process.args, timeout)
        try:
            if payload is None:
                result = process.wait(timeout=min(1, remaining))
                check_process_job()
                return result
            result = process.communicate(payload if first else None, timeout=min(1, remaining))
            check_process_job()
            return result
        except subprocess.TimeoutExpired:
            first = False
