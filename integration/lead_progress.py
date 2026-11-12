import json
from datetime import UTC, datetime

from sqlalchemy import select

from app.database import database
from app.models import Job, Target, User
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualLeadProgressCases(E2ESequenceCase):
    def test_actual_history_selection_and_detail_show_owned_incomplete_progress_without_finishing_job_or_mutating_sql(self):
        parent = self.tick(self.begin(["lead-flow"]))
        child = self.tick(self.child(parent, "lead-flow"))
        users = set(database.session.scalars(select(User.id)))
        targets = set(database.session.scalars(select(Target.id)))
        original = json.dumps(child.payload, sort_keys=True)
        state = child.payload["state"]
        path = self.directory / "responses" / (state["task_id"] + ".progress")
        progress = {
            "id": state["task_id"],
            "jobId": child.id,
            "checkedAt": datetime.now(UTC).isoformat(),
            "checks": ["desktop_draft"],
            "steps": [{"id": "desktop_draft", "status": "PASSED", "duration_ms": 4}],
            "active_step": "desktop_saved",
        }
        path.write_text(json.dumps(progress))
        path.chmod(0o640)
        expected = {"completed": 1, "total": 8, "phase": "Desktop-Änderung wird gemeinsam gespeichert"}
        for route in ["/api/e2e-tests", f"/api/e2e-tests/runs/lead-{child.id}", f"/api/e2e-tests/sequences/{parent.id}"]:
            with self.subTest(route=route):
                self.assertEqual(self.client.get(route).status_code, 401)
                self.assertEqual(self.freelancer_client.get(route).status_code, 403)
                response = self.admin_client.get(route)
                self.assertEqual(response.status_code, 200)
                record = response.json
                if "active" in record:
                    summary = next(item for item in record["active"] if item["id"] == f"lead-{child.id}")
                else:
                    summary = record.get("summary") or record["current_run"]
                self.assertEqual(summary["progress"], expected)
                self.assertNotIn(summary["status"], {"PASSED", "FAILED", "CANCELLED"})
        details = self.admin_client.get(f"/api/e2e-tests/runs/lead-{child.id}").json["lead"]
        self.assertEqual([item["status"] for item in details["checks"]], ["PASSED", "RUNNING", *["SKIPPED"] * 4])
        self.assertIsNone(details["completed_at"])
        database.session.expire_all()
        self.assertEqual(json.dumps(database.session.get(Job, child.id).payload, sort_keys=True), original)
        self.assertEqual(set(database.session.scalars(select(User.id))), users)
        self.assertEqual(set(database.session.scalars(select(Target.id))), targets)

    def test_actual_invalid_or_terminal_live_progress_never_changes_durable_failure_or_cleanup_evidence(self):
        parent = self.tick(self.begin(["lead-flow"]))
        child = self.tick(self.child(parent, "lead-flow"))
        state = child.payload["state"]
        path = self.directory / "responses" / (state["task_id"] + ".progress")
        path.write_text(json.dumps({"status": "PASSED", "jobId": child.id, "checks": ["foreign"]}))
        path.chmod(0o640)
        detail = self.admin_client.get(f"/api/e2e-tests/runs/lead-{child.id}").json
        self.assertEqual(detail["lead"]["checks"], [])
        self.assertEqual(detail["summary"]["progress"]["completed"], 0)
        self.assertNotEqual(detail["summary"]["status"], "PASSED")
        child.payload = {**child.payload, "pending_result": {"status": "FAILED"}}
        database.session.commit()
        with self.subTest(case="unfinished-cleanup-has-own-phase-and-no-terminal-success"):
            detail = self.admin_client.get(f"/api/e2e-tests/runs/lead-{child.id}").json
            self.assertEqual(detail["summary"]["progress"], {"completed": 0, "total": 8, "phase": "Eigene Testdaten bereinigen"})
            self.assertNotIn(detail["summary"]["status"], {"PASSED", "FAILED", "CANCELLED"})
            self.assertIsNone(detail["lead"]["completed_at"])
        report = {
            "status": "FAILED",
            "completed_at": datetime.now(UTC).isoformat(),
            "checks": [{"id": "cleanup", "name": "Own durable cleanup", "status": "PASSED", "duration_ms": 1, "message": None}],
        }
        child.payload = {**child.payload, "report": report}
        child.status = "DONE"
        database.session.commit()
        detail = self.admin_client.get(f"/api/e2e-tests/runs/lead-{child.id}").json
        with self.subTest(case="terminal-failure-and-durable-cleanup-win-over-old-live-file"):
            self.assertEqual(detail["summary"]["status"], "FAILED")
            self.assertIsNone(detail["summary"]["progress"])
            self.assertEqual(detail["lead"]["checks"], report["checks"])
