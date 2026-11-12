from copy import deepcopy
from datetime import UTC, datetime, timedelta

from flask import g
from sqlalchemy.orm.attributes import flag_modified

from app.build_progress import JobLeaseLost
from app.database import database
from app.models import Job
from app.test_start_guard import require_idle_test_runtime
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualE2ESequenceRecoveryCases(E2ESequenceCase):
    def test_corrupt_selection_protocol_cannot_start_child_or_produce_success(self):
        corruptions = [
            {"version": True},
            {"version": "1"},
            {"test_ids": ["lead-flow", "lead-flow"]},
            {"results": [{"scenario": "lead-flow", "status": []}]},
            {"results": [{"scenario": "lead-flow", "status": {}}]},
            {"results": [{"scenario": "lead-flow", "status": "SKIPPED", "run_id": None}]},
        ]
        for index, changes in enumerate(corruptions):
            with self.subTest(changes=changes):
                parent = self.begin(["lead-flow"], f"{index:032x}")
                parent.payload = {**parent.payload, **changes}
                flag_modified(parent, "payload")
                database.session.commit()
                parent = self.tick(parent)
                self.assertEqual(parent.status, "FAILED", {"changes": changes, "error": parent.last_error, "payload": parent.payload})
                self.assertNotEqual(parent.payload["status"], "PASSED")
                self.assertIsNone(self.child(parent, "lead-flow"))

    def test_website_cancel_keeps_parent_active_until_controlled_reset_is_complete(self):
        parent = self.tick(self.begin(["website-flow"]))
        self.admin_client.post(f"/api/e2e-tests/sequences/{parent.id}/cancel", json={"confirmed": True}, headers=self.headers)
        parent = self.tick(parent)
        self.assertEqual((parent.payload["status"], self.child(parent, "website-flow").status), ("CANCELLING", "RESETTING"))
        self.assertNotIn("completed_at", parent.payload)
        self.finish_child(parent, "website-flow", "FAILED")
        parent = self.tick(parent)
        parent = self.tick(parent)
        self.assertEqual((parent.status, parent.payload["status"], parent.payload["results"][0]["status"]), ("DONE", "CANCELLED", "CANCELLED"))

    def test_failed_lead_with_unfinished_fixture_is_requeued_for_its_own_cleanup_before_parent_continues(self):
        parent = self.tick(self.begin(["lead-flow"]))
        child = self.child(parent, "lead-flow")
        child.status = "FAILED"
        child.payload = {**child.payload, "state": {"own-controlled-fixture": True}, "report": {"status": "FAILED", "checks": []}}
        database.session.commit()
        parent = self.tick(parent)
        child = self.child(parent, "lead-flow")
        self.assertEqual((parent.payload["status"], child.status), ("CLEANING", "PENDING"))
        self.assertEqual(child.payload["pending_result"]["status"], "FAILED")
        self.assertNotIn("completed_at", parent.payload)

    def test_failed_clean_child_does_not_hide_failure_when_later_selected_child_passes(self):
        parent = self.tick(self.begin())
        self.finish_child(parent, "lead-flow", "FAILED")
        parent = self.tick(parent)
        parent = self.tick(parent)
        self.finish_child(parent, "website-flow")
        parent = self.tick(parent)
        parent = self.tick(parent)
        self.assertEqual(parent.payload["status"], "FAILED")
        self.assertEqual([row["status"] for row in parent.payload["results"]], ["FAILED", "PASSED"])

    def test_missing_website_cleanup_cannot_become_parent_success_or_start_next_selected_test(self):
        parent = self.tick(self.begin(["website-flow", "lead-flow"]))
        child = self.child(parent, "website-flow")
        child.status, child.active_slot, child.completed_at = "PASSED", None, datetime.now(UTC)
        database.session.commit()
        parent = self.tick(parent)
        self.assertEqual(parent.status, "FAILED")
        self.assertNotEqual(parent.payload["status"], "PASSED")
        self.assertIsNone(self.child(parent, "lead-flow"))

    def test_internal_parent_exception_cannot_be_forged_without_own_current_worker_lease(self):
        parent = self.begin(["lead-flow"])
        original = deepcopy(parent.payload)
        for identifier in [parent.id, True, "1"]:
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                require_idle_test_runtime(identifier)
        for envelope in [{"id": parent.id + 1, "kind": "E2E_SEQUENCE"}, {"id": parent.id, "kind": "ADMIN_TEST"}]:
            g.job_envelope = envelope
            try:
                with self.subTest(envelope=envelope), self.assertRaises(ValueError):
                    require_idle_test_runtime(parent.id)
            finally:
                g.pop("job_envelope", None)
        parent.status, parent.lease_token, parent.lease_until = "RUNNING", "a" * 32, datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        g.job_envelope = {"id": parent.id, "kind": "E2E_SEQUENCE", "token": "a" * 32}
        try:
            with self.assertRaises(JobLeaseLost):
                require_idle_test_runtime(parent.id)
        finally:
            g.pop("job_envelope", None)
            database.session.rollback()
        self.assertEqual(self.record(parent.id).payload, original)
        self.assertEqual(database.session.query(Job).filter_by(kind="ADMIN_TEST").count(), 0)
