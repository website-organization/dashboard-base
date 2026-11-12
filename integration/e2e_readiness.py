from sqlalchemy import select

from app.database import database
from app.models import AuditLog, Customer, Job, MockRun, Target
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualE2EPrerequisiteCases(E2ESequenceCase):
    def test_missing_mail_configuration_disables_only_website_catalog_and_rejects_before_any_start_record(self):
        self.application.config["GMAIL_CREDENTIALS_FILE"] = None
        response = self.admin_client.get("/api/e2e-tests/catalog")
        self.assertEqual(response.status_code, 200)
        catalog = {row["id"]: row for row in response.json["tests"]}
        self.assertTrue(catalog["lead-flow"]["ready"])
        for scenario in ["website-flow", "website-preview-flow", "website-update-flow"]:
            with self.subTest(scenario=scenario):
                self.assertFalse(catalog[scenario]["ready"])
                self.assertIn("Gmail", catalog[scenario]["unavailable_reason"])
                body = {"confirmed": True, "request_key": "a" * 32, "test_ids": [scenario]}
                response = self.admin_client.post("/api/e2e-tests/sequences", json=body, headers=self.headers)
                self.assertEqual(response.status_code, 503)
                self.assertIn("Gmail", response.json["message"])
        body = {"confirmed": True, "request_key": "b" * 32}
        response = self.admin_client.post("/api/mock-websites/runs", json=body, headers=self.headers)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(database.session.query(Job).count(), 0)
        self.assertEqual(database.session.query(MockRun).count(), 0)
        self.assertEqual(database.session.query(Customer).count(), 0)
        self.assertTrue(all(target.telephone_status == "NOT_CALLED" for target in database.session.scalars(select(Target))))
        self.assertEqual(database.session.query(AuditLog).filter(AuditLog.action.in_(["E2E_SEQUENCE_REQUESTED", "MOCK_RUN_REQUESTED"])).count(), 0)

    def test_accepted_legacy_run_and_selection_replay_survive_lost_configuration_without_duplicate_runner_or_audit(self):
        body = {"confirmed": True, "request_key": "c" * 32}
        first = self.admin_client.post("/api/mock-websites/runs", json=body, headers=self.headers)
        self.assertEqual(first.status_code, 202)
        selection = self.begin(["website-preview-flow"], "d" * 32)
        self.application.config["GMAIL_CREDENTIALS_FILE"] = None
        replay = self.admin_client.post("/api/mock-websites/runs", json=body, headers=self.headers)
        self.assertEqual((replay.status_code, replay.json["id"]), (202, first.json["id"]))
        self.assertEqual(self.begin(["website-preview-flow"], "d" * 32).id, selection.id)
        self.assertEqual(database.session.query(MockRun).count(), 1)
        self.assertEqual(database.session.query(Job).filter_by(kind="MOCK_RUN").count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MOCK_RUN_REQUESTED").count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="E2E_SEQUENCE_REQUESTED").count(), 1)

    def test_queued_website_selection_waits_for_lost_configuration_without_spawning_child_and_resumes_same_parent(self):
        parent = self.begin(["website-update-flow"])
        configured = self.application.config["GMAIL_CREDENTIALS_FILE"]
        self.application.config["GMAIL_CREDENTIALS_FILE"] = None
        parent = self.tick(parent)
        self.assertEqual((parent.status, parent.payload["status"], parent.attempts), ("PENDING", "WAITING", 0))
        self.assertEqual(parent.wait_reason, "E2E_PREREQUISITE_PENDING")
        self.assertIn("Gmail", parent.payload["wait_reason"])
        self.assertIsNone(self.child(parent, "website-update-flow"))
        self.assertEqual(database.session.query(Customer).count(), 0)
        self.application.config["GMAIL_CREDENTIALS_FILE"] = configured
        self.ready()
        resumed = self.tick(parent)
        self.assertEqual((resumed.id, resumed.payload["status"]), (parent.id, "RUNNING"))
        self.assertEqual(self.child(resumed, "website-update-flow").report["scenario"], "website-update-flow")
        self.assertEqual(database.session.query(Job).filter_by(kind="MOCK_RUN").count(), 1)

    def test_lost_configuration_never_blocks_actual_own_cancel_cleanup_or_creates_next_selected_scenario(self):
        parent = self.tick(self.begin(["website-preview-flow", "website-update-flow"]))
        run = self.child(parent, "website-preview-flow")
        job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + run.id))
        self.application.config["GMAIL_CREDENTIALS_FILE"] = None
        response = self.admin_client.post(f"/api/e2e-tests/sequences/{parent.id}/cancel", json={"confirmed": True}, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        parent = self.tick(parent)
        self.assertEqual(self.child(parent, "website-preview-flow").status, "RESETTING")
        for _ in range(6):
            self.tick(job)
            database.session.refresh(run)
            if run.active_slot is None:
                break
        self.assertEqual((run.active_slot, run.error, run.report["cleanup_step"][0]["status"]), (None, "ADMIN_CANCELLED", "PASSED"))
        parent = self.tick(self.tick(parent))
        self.assertEqual((parent.status, parent.payload["status"]), ("DONE", "CANCELLED"))
        self.assertEqual([row["status"] for row in parent.payload["results"]], ["CANCELLED", "SKIPPED"])
        self.assertIsNone(self.child(parent, "website-update-flow"))
        self.assertEqual(database.session.query(Customer).count(), 0)

    def test_all_four_ready_scenarios_can_be_queued_and_cancelled_before_any_child_without_fabricating_results(self):
        selected = ["lead-flow", "website-flow", "website-preview-flow", "website-update-flow"]
        catalog = self.admin_client.get("/api/e2e-tests/catalog").json["tests"]
        self.assertEqual([row["id"] for row in catalog], selected)
        self.assertTrue(all(row["ready"] for row in catalog))
        parent = self.begin(selected)
        self.assertEqual(parent.payload["test_ids"], selected)
        self.assertEqual(parent.payload["results"], [])
        self.admin_client.post(f"/api/e2e-tests/sequences/{parent.id}/cancel", json={"confirmed": True}, headers=self.headers)
        parent = self.tick(parent)
        self.assertEqual((parent.status, parent.payload["status"]), ("DONE", "CANCELLED"))
        self.assertEqual([row["status"] for row in parent.payload["results"]], ["SKIPPED"] * 4)
        self.assertEqual(database.session.query(MockRun).count(), 0)
        self.assertEqual(database.session.query(Job).filter(Job.kind.in_(["MOCK_RUN", "ADMIN_TEST"])).count(), 0)
