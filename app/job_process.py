import subprocess
import time

from flask import g, has_app_context

from app.job_lease_monitor import valid_process_lease


def check_process_job(*, cached=False):
    if not has_app_context():
        return
    envelope = g.get("job_envelope")
    if envelope is None:
        observer = g.get("technical_cleanup_observer")
        if observer:
            observer()
        return
    from app.build_progress import JobLeaseLost

    if not valid_process_lease(envelope, cached):
        raise JobLeaseLost("Auftrag wurde pausiert oder abgebrochen.")
    if observer := g.get("technical_cleanup_observer"):
        observer()


def wait_job_process(process, timeout, payload=None):
    deadline = time.monotonic() + timeout
    first = True
    while True:
        check_process_job(cached=True)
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
