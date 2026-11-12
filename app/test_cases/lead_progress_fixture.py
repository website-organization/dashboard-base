import json
import os
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from flask import Flask

from app.admin_lead_labels import lead_checks


class LeadProgressFixture(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="own-lead-progress-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.application = Flask(__name__)
        self.application.config.update(MOCK_BROWSER_RESPONSES=str(self.directory), MOCK_BROWSER_UID=os.geteuid())
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.state = {"task_id": "a" * 32, "expires_at": (datetime.now(UTC) + timedelta(minutes=4)).isoformat()}
        self.job = SimpleNamespace(id=23, status="PENDING", payload={"state": self.state})
        self.report = {"status": "RUNNING", "checks": []}
        self.path = self.directory / (self.state["task_id"] + ".progress")

    def progress(self, count=2, active=True):
        names = list(lead_checks)
        return {
            "id": self.state["task_id"],
            "jobId": self.job.id,
            "checkedAt": datetime.now(UTC).isoformat(),
            "checks": names[:count],
            "steps": [{"id": name, "status": "PASSED", "duration_ms": index} for index, name in enumerate(names[:count])],
            "active_step": names[count] if active and count < len(names) else None,
        }

    def publish(self, value):
        self.path.write_text(json.dumps(value))
        self.path.chmod(0o640)
