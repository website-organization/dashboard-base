from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.database import database
from app.models import Target, User
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualE2ESequenceCleanupCases(E2ESequenceCase):
    def identities(self):
        return set(database.session.scalars(select(User.id))), set(database.session.scalars(select(Target.id)))

    def prepared(self):
        parent = self.tick(self.begin(["lead-flow"]))
        child = self.tick(self.child(parent, "lead-flow"))
        self.assertEqual((child.status, child.attempts), ("PENDING", 0))
        self.assertTrue((self.directory / "requests" / (child.payload["state"]["task_id"] + ".json")).is_file())
        return parent, child

    def completed_failure(self, parent, child, identities):
        child = self.tick(child)
        self.assertEqual((child.status, child.payload["report"]["status"]), ("DONE", "FAILED"))
        checks = {check["id"]: check["status"] for check in child.payload["report"]["checks"]}
        self.assertEqual(checks.get("cleanup"), "PASSED")
        self.assertFalse((self.directory / "requests" / (child.payload["state"]["task_id"] + ".json")).exists())
        self.assertEqual(self.identities(), identities)
        parent = self.tick(parent)
        parent = self.tick(parent)
        self.assertEqual((parent.status, parent.payload["status"]), ("DONE", "FAILED"))
        self.assertEqual([row["status"] for row in parent.payload["results"]], ["FAILED"])

    def test_actual_expired_browser_loss_keeps_cleanup_pending_until_own_request_file_is_removed_after_recovery(self):
        identities = self.identities()
        parent, child = self.prepared()
        state = {**child.payload["state"], "expires_at": (datetime.now(UTC) - timedelta(seconds=1)).isoformat()}
        child.payload = {**child.payload, "state": state}
        database.session.commit()
        self.application.config.update(MOCK_BROWSER_REQUESTS=None, MOCK_BROWSER_RESPONSES=None)
        child = self.tick(child)
        self.assertEqual((child.status, child.attempts, child.payload["report"]["status"]), ("PENDING", 0, "RUNNING"))
        self.assertNotIn("completed_at", child.payload["report"])
        self.assertEqual(child.payload["pending_result"]["status"], "FAILED")
        self.assertEqual(self.identities(), identities)
        parent = self.tick(parent)
        self.assertEqual((parent.payload["status"], parent.payload["results"]), ("CLEANING", []))
        self.assertTrue((self.directory / "requests" / (state["task_id"] + ".json")).is_file())
        self.application.config.update(
            MOCK_BROWSER_REQUESTS=str(self.directory / "requests"), MOCK_BROWSER_RESPONSES=str(self.directory / "responses")
        )
        self.completed_failure(parent, self.child(parent, "lead-flow"), identities)

    def test_actual_terminal_child_without_cleanup_proof_is_reopened_only_for_own_cleanup_and_retains_failure(self):
        identities = self.identities()
        parent, child = self.prepared()
        child.status = "DONE"
        child.payload = {**child.payload, "report": {"status": "FAILED", "checks": [], "completed_at": datetime.now(UTC).isoformat()}}
        database.session.commit()
        parent = self.tick(parent)
        child = self.child(parent, "lead-flow")
        self.assertEqual((parent.payload["status"], child.status, child.payload["report"]["status"]), ("CLEANING", "PENDING", "RUNNING"))
        self.assertIsNone(child.payload["report"]["completed_at"])
        self.assertEqual(child.payload["pending_result"]["status"], "FAILED")
        self.completed_failure(parent, child, identities)

    def test_actual_browser_loss_before_fixture_creation_fails_child_without_creating_or_deleting_contacts(self):
        identities = self.identities()
        parent = self.tick(self.begin(["lead-flow"]))
        self.application.config.update(MOCK_BROWSER_REQUESTS=None, MOCK_BROWSER_RESPONSES=None)
        child = self.child(parent, "lead-flow")
        for _ in range(5):
            child = self.tick(child)
        self.assertEqual((child.status, child.attempts, child.last_error), ("FAILED", 5, "ValueError"))
        self.assertNotIn("state", child.payload)
        self.assertEqual(self.identities(), identities)
        self.assertFalse(list((self.directory / "requests").iterdir()))
        parent = self.tick(parent)
        parent = self.tick(parent)
        self.assertEqual((parent.status, parent.payload["status"]), ("DONE", "FAILED"))

    def test_actual_cancel_during_browser_loss_waits_for_own_request_cleanup_before_cancelled_result(self):
        identities = self.identities()
        parent, child = self.prepared()
        response = self.admin_client.post(f"/api/e2e-tests/sequences/{parent.id}/cancel", json={"confirmed": True}, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        parent = self.tick(parent)
        child = self.child(parent, "lead-flow")
        self.application.config.update(MOCK_BROWSER_REQUESTS=None, MOCK_BROWSER_RESPONSES=None)
        child = self.tick(child)
        self.assertEqual((child.status, child.attempts), ("PENDING", 0))
        self.assertEqual(
            self.identities(), (identities[0] | set(child.payload["state"]["users"]), identities[1] | set(child.payload["state"]["targets"]))
        )
        self.assertNotIn("completed_at", child.payload["report"])
        state = {**child.payload["state"], "expires_at": (datetime.now(UTC) - timedelta(seconds=1)).isoformat()}
        child.payload = {**child.payload, "state": state}
        database.session.commit()
        self.application.config.update(MOCK_BROWSER_REQUESTS=None, MOCK_BROWSER_RESPONSES=None)
        child = self.tick(child)
        parent = self.tick(parent)
        self.assertEqual((parent.payload["status"], parent.payload["results"]), ("CANCELLING", []))
        self.assertNotIn("completed_at", child.payload["report"])
        self.assertEqual(self.identities(), identities)
        self.assertTrue((self.directory / "requests" / (state["task_id"] + ".json")).is_file())
        self.application.config.update(
            MOCK_BROWSER_REQUESTS=str(self.directory / "requests"), MOCK_BROWSER_RESPONSES=str(self.directory / "responses")
        )
        child = self.tick(self.child(parent, "lead-flow"))
        self.assertEqual((child.status, child.payload["report"]["status"]), ("DONE", "CANCELLED"))
        self.assertFalse((self.directory / "requests" / (state["task_id"] + ".json")).exists())
        self.assertEqual(self.identities(), identities)
        parent = self.tick(parent)
        parent = self.tick(parent)
        self.assertEqual((parent.status, parent.payload["status"]), ("DONE", "CANCELLED"))
        self.assertEqual([row["status"] for row in parent.payload["results"]], ["CANCELLED"])
