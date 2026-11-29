from app.database import database
from app.mock_run_schedule import schedule_mock_recovery
from app.models import Job, MockRun
from integration.inventory_fixtures import InventoryCase


class JobControlRecoveryCases(InventoryCase):
    def test_scheduler_respects_manual_cancellation_and_pause(self):
        run = MockRun(id="a" * 32, request_key="b" * 32, requested_by=self.admin.id, status="RUNNING", stage="PREPARE")
        job = Job(kind="MOCK_RUN", payload={"run_id": run.id}, deduplication_key="mock-run:" + run.id, status="CANCELLED", last_error="MANUAL_CANCEL")
        database.session.add_all([run, job])
        database.session.commit()
        schedule_mock_recovery()
        database.session.expire_all()
        self.assertEqual(job.status, "CANCELLED")
        self.assertEqual(run.stage, "PREPARE")
        job.status, job.last_error, job.paused = "PENDING", None, True
        database.session.commit()
        schedule_mock_recovery()
        database.session.expire_all()
        self.assertTrue(job.paused)
        self.assertEqual(job.status, "PENDING")
