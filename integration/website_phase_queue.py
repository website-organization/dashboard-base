from copy import deepcopy
from unittest.mock import patch

from sqlalchemy import select

from app.database import database
from app.mock_run_dispatch import steps
from app.mock_run_state import save_mock_step
from app.models import Customer, Job, MockRunSite
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualWebsitePhaseQueueCases(E2ESequenceCase):
    def test_actual_preparation_records_next_phase_before_queued_build_can_hide_waiting_time(self):
        parent = self.tick(self.begin(["website-flow"]))
        run = self.child(parent, "website-flow")
        job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + run.id))
        self.tick(job)
        case = database.session.scalar(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id))
        preparation, queued = case.report["step_evidence"]
        queued = deepcopy(queued)
        self.assertEqual(queued["started_at"], preparation["completed_at"])
        self.assertEqual((queued["status"], queued["attempts"], queued["wait_reason"]), ("WAITING", 0, "MOCK_PHASE_EXECUTION_PENDING"))
        detail = self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json
        self.assertEqual((detail["summary"]["progress"]["completed"], detail["summary"]["progress"]["total"]), (1, 28))
        self.assertIn("Website erstellen", detail["summary"]["progress"]["phase"])
        self.assertIn("wartet", detail["summary"]["progress"]["phase"])
        self.assertEqual(detail["website"]["cases"][0]["step_evidence"][1]["attempts"], 0)
        self.tick(job)
        database.session.refresh(case)
        polled = case.report["step_evidence"][1]
        self.assertEqual((polled["status"], polled["attempts"]), ("WAITING", 1))
        self.assertEqual(polled["started_at"], queued["started_at"])

    def test_controlled_unexecuted_phase_cancel_and_actual_cleanup_keep_real_entry_time_without_fabricating_execution(self):
        parent = self.tick(self.begin(["website-preview-flow"]))
        run = self.child(parent, "website-preview-flow")
        job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + run.id))
        with patch.dict(steps, {"PREPARE": lambda case: save_mock_step(case, "INITIAL_BUILD")}):
            self.tick(job)
        case = database.session.scalar(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id))
        queued = deepcopy(case.report["step_evidence"][1])
        self.assertEqual(database.session.query(Customer).count(), 0)
        response = self.admin_client.post(f"/api/mock-websites/runs/{run.id}/cancel", json={"confirmed": True}, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        database.session.refresh(case)
        database.session.refresh(run)
        stopped = case.report["step_evidence"][1]
        self.assertEqual((stopped["status"], stopped["attempts"], stopped["error"]), ("CANCELLED", 0, "ADMIN_CANCELLED"))
        self.assertEqual(stopped["started_at"], queued["started_at"])
        cleanup = deepcopy(run.report["cleanup_step"][0])
        self.assertEqual((cleanup["status"], cleanup["attempts"]), ("WAITING", 0))
        for _ in range(6):
            self.tick(job)
            database.session.refresh(run)
            if run.active_slot is None:
                break
        self.assertEqual((run.active_slot, run.status, run.error), (None, "FAILED", "ADMIN_CANCELLED"))
        completed = run.report["cleanup_step"][0]
        self.assertEqual(completed["status"], "PASSED")
        self.assertGreaterEqual(completed["attempts"], 1)
        self.assertEqual(completed["started_at"], cleanup["started_at"])
        self.assertEqual(database.session.query(Customer).count(), 0)
