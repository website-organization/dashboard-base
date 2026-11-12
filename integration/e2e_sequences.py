from copy import deepcopy
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from app.build_progress import JobLeaseLost
from app.database import database
from app.e2e_sequence_children import sequence_child_key
from app.models import AuditLog, Job, MockRun
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualE2ESequenceCases(E2ESequenceCase):
    def test_real_worker_starts_selected_runners_in_order_and_retains_each_controlled_child_result(self):
        parent = self.begin()
        parent = self.tick(parent)
        self.assertEqual((parent.status, parent.payload["status"], parent.attempts), ("PENDING", "RUNNING", 0))
        self.assertIsNotNone(self.child(parent, "lead-flow"))
        self.assertIsNone(self.child(parent, "website-flow"))
        self.finish_child(parent, "lead-flow")
        parent = self.tick(parent)
        self.assertEqual(len(parent.payload["results"]), 1)
        parent = self.tick(parent)
        self.assertIsNotNone(self.child(parent, "website-flow"))
        self.finish_child(parent, "website-flow")
        parent = self.tick(parent)
        parent = self.tick(parent)
        self.assertEqual((parent.status, parent.payload["status"]), ("DONE", "PASSED"))
        self.assertEqual([row["scenario"] for row in parent.payload["results"]], ["lead-flow", "website-flow"])
        self.assertEqual(database.session.query(Job).filter_by(kind="ADMIN_TEST").count(), 1)
        self.assertEqual(database.session.query(MockRun).count(), 1)

    def test_child_commit_without_parent_checkpoint_is_recovered_without_creating_second_runner(self):
        parent = self.begin(["lead-flow"])

        def lose_checkpoint(_job, **_values):
            current = database.session.get(Job, parent.id)
            current.lease_token = "f" * 32
            current.lease_until = datetime.now(UTC) - timedelta(seconds=1)
            database.session.commit()
            raise JobLeaseLost("Own controlled interruption after child commit")

        with patch("app.e2e_sequence_runtime.save_sequence", side_effect=lose_checkpoint):
            parent = self.tick(parent)
        self.assertEqual(parent.status, "RUNNING")
        self.assertNotIn("current_run_id", parent.payload)
        child_id = self.child(parent, "lead-flow").id
        parent = self.tick(parent)
        self.assertEqual(parent.payload["current_run_id"], "lead-" + str(child_id))
        self.assertEqual(database.session.query(Job).filter_by(kind="ADMIN_TEST").count(), 1)

    def test_fifo_selection_cannot_bypass_older_selection_or_legacy_active_runtime(self):
        older = self.begin(["lead-flow"], "1" * 32)
        newer = self.begin(["lead-flow"], "2" * 32)
        newer = self.tick(newer)
        self.assertEqual(newer.payload["status"], "QUEUED")
        self.assertIsNone(self.child(newer, "lead-flow"))
        legacy = self.lead(20, "RUNNING")
        older = self.tick(older)
        self.assertEqual(older.payload["status"], "WAITING")
        legacy.status = "DONE"
        database.session.commit()
        older = self.tick(older)
        self.finish_child(older, "lead-flow")
        older = self.tick(older)
        older = self.tick(older)
        self.assertEqual(older.status, "DONE")
        newer = self.tick(newer)
        self.assertNotEqual(self.child(older, "lead-flow").id, self.child(newer, "lead-flow").id)

    def test_cancel_before_first_child_skips_unexecuted_scenarios_without_creating_runner(self):
        parent = self.begin()
        route = f"/api/e2e-tests/sequences/{parent.id}/cancel"
        for _ in range(2):
            self.assertEqual(self.admin_client.post(route, json={"confirmed": True}, headers=self.headers).status_code, 200)
        parent = self.tick(parent)
        self.assertEqual((parent.status, parent.payload["status"]), ("DONE", "CANCELLED"))
        self.assertEqual([row["status"] for row in parent.payload["results"]], ["SKIPPED", "SKIPPED"])
        self.assertEqual(database.session.query(Job).filter_by(kind="ADMIN_TEST").count(), 0)
        self.assertEqual(database.session.query(MockRun).count(), 0)
        self.assertEqual(self.admin_client.post(route, json={"confirmed": True}, headers=self.headers).json["status"], "CANCELLED")
        self.assertEqual(database.session.query(AuditLog).filter_by(action="E2E_SEQUENCE_CANCELLED").count(), 1)

    def test_cancel_active_child_waits_for_controlled_cleanup_and_does_not_start_next_scenario(self):
        parent = self.tick(self.begin())
        route = f"/api/e2e-tests/sequences/{parent.id}/cancel"
        self.admin_client.post(route, json={"confirmed": True}, headers=self.headers)
        parent = self.tick(parent)
        self.assertEqual(parent.payload["status"], "CANCELLING")
        self.assertTrue(self.child(parent, "lead-flow").payload["cancel_requested"])
        self.assertNotIn("completed_at", parent.payload)
        self.finish_child(parent, "lead-flow", "CANCELLED")
        parent = self.tick(parent)
        parent = self.tick(parent)
        self.assertEqual([row["status"] for row in parent.payload["results"]], ["CANCELLED", "SKIPPED"])
        self.assertIsNone(self.child(parent, "website-flow"))

    def test_foreign_child_cannot_be_adopted_or_mutated(self):
        parent = self.begin(["lead-flow"])
        foreign = self.lead(44, "RUNNING")
        foreign.deduplication_key = "admin-test:" + sequence_child_key(parent, "lead-flow")
        foreign.payload = {**foreign.payload, "requested_by": self.freelancer.id}
        original = deepcopy(foreign.payload)
        database.session.commit()
        parent = self.tick(parent)
        self.assertEqual(parent.status, "FAILED")
        self.assertEqual(database.session.get(Job, foreign.id).payload, original)

    def test_forged_success_without_owned_terminal_child_cannot_be_reported_as_passed(self):
        parent = self.begin(["lead-flow"])
        parent.payload = {**parent.payload, "results": [{"scenario": "lead-flow", "run_id": "lead-123", "status": "PASSED"}]}
        database.session.commit()
        parent = self.tick(parent)
        self.assertEqual(parent.status, "FAILED")
        self.assertNotEqual(parent.payload["status"], "PASSED")
        self.assertIsNone(self.child(parent, "lead-flow"))

    def test_unavailable_browser_defers_without_consuming_retry_attempt_or_spawning_child(self):
        parent = self.begin(["lead-flow"])
        (self.directory / "responses" / ".ready").unlink()
        parent = self.tick(parent)
        self.assertEqual((parent.payload["status"], parent.wait_reason, parent.attempts), ("WAITING", "E2E_PREREQUISITE_PENDING", 0))
        self.assertIsNone(self.child(parent, "lead-flow"))
        self.ready()
        parent = self.tick(parent)
        self.assertIsNotNone(self.child(parent, "lead-flow"))
