import json
import os
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.database import database
from app.e2e_sequence_children import owned_sequence_child
from app.models import Job, JobAttempt, MockRunSite
from app.worker import process_once
from integration.e2e_fixtures import E2EControlCase


class E2ESequenceCase(E2EControlCase):
    def setUp(self):
        super().setUp()
        self.setup_sites()

    def begin(self, selected=None, key="e" * 32):
        body = {"confirmed": True, "request_key": key, "test_ids": selected or ["lead-flow", "website-flow"]}
        response = self.admin_client.post("/api/e2e-tests/sequences", json=body, headers=self.headers)
        self.assertEqual(response.status_code, 202, response.json)
        return database.session.get(Job, response.json["id"])

    def record(self, identifier):
        database.session.expire_all()
        return database.session.get(Job, identifier)

    def tick(self, parent):
        identifier = parent.id
        for row in database.session.scalars(select(Job).where(Job.status == "PENDING")):
            row.available_at = datetime.now(UTC) + timedelta(hours=1)
        database.session.flush()
        row = self.record(identifier)
        row.available_at = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        self.assertTrue(process_once(self.application))
        self.assertEqual(database.session.scalars(select(JobAttempt).order_by(JobAttempt.id.desc()).limit(1)).one().job_id, identifier)
        return self.record(identifier)

    def child(self, parent, scenario):
        return owned_sequence_child(self.record(parent.id), scenario)

    def finish_child(self, parent, scenario, status="PASSED"):
        child = self.child(parent, scenario)
        self.assertIsNotNone(child)
        if scenario == "lead-flow":
            child.status, child.finished_at = "DONE", datetime.now(UTC)
            child.payload = {
                **child.payload,
                "report": {
                    "status": status,
                    "completed_at": datetime.now(UTC).isoformat(),
                    "checks": [{"id": "cleanup", "status": "PASSED", "name": "Controlled child boundary"}],
                },
            }
        else:
            child.status, child.active_slot, child.completed_at = status, None, datetime.now(UTC)
            for case in database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == child.id)):
                case.stage, case.report = "RESET_COMPLETE", {**case.report, "complete": status == "PASSED"}
            job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + child.id))
            job.status, job.finished_at = "DONE", datetime.now(UTC)
        database.session.commit()
        return child

    def ready(self):
        (self.directory / "responses" / ".ready").write_text(json.dumps({"uid": os.getuid(), "protocol": 1, "at": datetime.now(UTC).isoformat()}))
