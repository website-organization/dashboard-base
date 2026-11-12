import json
from datetime import UTC, datetime
from unittest.mock import patch

from sqlalchemy import select

from app.database import database
from app.models import Target, User
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualLeadMeasurementCases(E2ESequenceCase):
    def test_actual_failed_browser_protocol_retains_measured_failure_and_skips_unexecuted_steps_after_real_cleanup(self):
        users = set(database.session.scalars(select(User.id)))
        targets = set(database.session.scalars(select(Target.id)))
        parent = self.tick(self.begin(["lead-flow"]))
        child = self.tick(self.child(parent, "lead-flow"))
        state = child.payload["state"]
        proof = {
            "id": state["task_id"],
            "jobId": child.id,
            "status": "FAILED",
            "checkedAt": datetime.now(UTC).isoformat(),
            "checks": ["desktop_draft"],
            "images": [],
            "error": "CONTROLLED_BROWSER_FAILURE",
            "steps": [{"id": "desktop_draft", "status": "PASSED", "duration_ms": 4}, {"id": "desktop_saved", "status": "FAILED", "duration_ms": 7}],
        }
        response = self.directory / "responses" / (state["task_id"] + ".json")
        response.write_text(json.dumps(proof))
        response.chmod(0o640)
        with patch("app.admin_lead_recovery.cleanup_lead_fixture", side_effect=OSError("Controlled own cleanup boundary")):
            child = self.tick(child)
        report = child.payload["report"]
        self.assertEqual((child.status, report["status"], report["error"]), ("PENDING", "RUNNING", "OWN_TEST_CLEANUP_PENDING"))
        self.assertNotIn("completed_at", report)
        self.assertEqual(report["checks"][-1]["status"], "RUNNING")
        self.assertEqual([check["status"] for check in report["checks"][:7]], ["PASSED", "FAILED", *["SKIPPED"] * 5])
        child = self.tick(child)
        report = child.payload["report"]
        self.assertEqual((child.status, report["status"], report["error"]), ("DONE", "FAILED", "CONTROLLED_BROWSER_FAILURE"))
        self.assertEqual([check["duration_ms"] for check in report["checks"][:7]], [4, 7, *[None] * 5])
        self.assertEqual(report["checks"][-1]["status"], "PASSED")
        self.assertIs(type(report["checks"][-1]["duration_ms"]), int)
        self.assertGreaterEqual(report["checks"][-1]["duration_ms"], 0)
        self.assertEqual(set(database.session.scalars(select(User.id))), users)
        self.assertEqual(set(database.session.scalars(select(Target.id))), targets)
        self.assertFalse((self.directory / "requests" / (state["task_id"] + ".json")).exists())
        parent = self.tick(self.tick(parent))
        self.assertEqual((parent.status, parent.payload["status"]), ("DONE", "FAILED"))
        detail = self.admin_client.get(f"/api/e2e-tests/runs/lead-{child.id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json["lead"]["checks"], report["checks"])

    def test_actual_recovered_terminal_cleanup_replaces_prior_failed_cleanup_instead_of_duplicating_contradictory_results(self):
        users = set(database.session.scalars(select(User.id)))
        targets = set(database.session.scalars(select(Target.id)))
        parent = self.tick(self.begin(["lead-flow"]))
        child = self.tick(self.child(parent, "lead-flow"))
        child.status = "DONE"
        child.payload = {
            **child.payload,
            "report": {
                "status": "FAILED",
                "completed_at": datetime.now(UTC).isoformat(),
                "checks": [
                    {
                        "id": "cleanup",
                        "name": "Own interrupted cleanup",
                        "status": "FAILED",
                        "duration_ms": None,
                        "message": "Controlled former cleanup failure",
                    }
                ],
                "error": "CONTROLLED_FORMER_FAILURE",
            },
        }
        database.session.commit()
        parent = self.tick(parent)
        child = self.tick(self.child(parent, "lead-flow"))
        report = child.payload["report"]
        self.assertEqual((child.status, report["status"], report["error"]), ("DONE", "FAILED", "CONTROLLED_FORMER_FAILURE"))
        cleanup = [check for check in report["checks"] if check["id"] == "cleanup"]
        self.assertEqual(len(cleanup), 1)
        self.assertEqual(cleanup[0]["status"], "PASSED")
        self.assertIs(type(cleanup[0]["duration_ms"]), int)
        self.assertEqual(set(database.session.scalars(select(User.id))), users)
        self.assertEqual(set(database.session.scalars(select(Target.id))), targets)
        parent = self.tick(self.tick(parent))
        self.assertEqual((parent.status, parent.payload["status"]), ("DONE", "FAILED"))
