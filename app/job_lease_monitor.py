from threading import Lock
from time import monotonic

from flask import current_app
from sqlalchemy import select

from app.database import database
from app.models import Job


class JobLeaseMonitor:
    def __init__(self):
        self.lock = Lock()
        self.entries = {}

    def valid(self, envelope, cached):
        key = (envelope["id"], envelope["token"])
        with self.lock:
            if key not in self.entries:
                self.entries = {key: entry for key, entry in self.entries.items() if entry["expires"] > monotonic() - 60 or entry["lock"].locked()}
                self.entries[key] = {"lock": Lock(), "expires": monotonic(), "valid": False}
            entry = self.entries[key]
        with entry["lock"]:
            if cached and entry["expires"] > monotonic():
                return entry["valid"]
            entry["expires"] = 0
            query = select(Job.id).where(Job.id == envelope["id"], Job.status == "RUNNING", Job.lease_token == envelope["token"])
            with database.engines["job_checks"].connect() as connection:
                valid = bool(connection.scalar(query))
            entry.update(valid=valid, expires=monotonic() + 0.5)
            return valid


def valid_process_lease(envelope, cached=False):
    monitor = current_app.extensions.setdefault("job_lease_monitor", JobLeaseMonitor())
    return monitor.valid(envelope, cached)
