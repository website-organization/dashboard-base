import json
from copy import deepcopy

from flask import g
from sqlalchemy import event, select, text

from app.build_progress import JobLeaseLost
from app.database import database
from app.mock_step_runtime import start_case_step
from app.models import AuditLog, Customer, Job, MockRunSite, WebsiteBuild
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualWebsitePhaseCases(E2ESequenceCase):
    def test_actual_worker_records_completed_waiting_repeated_and_failed_owned_website_phases(self):
        parent = self.tick(self.begin(["website-flow"]))
        run = self.child(parent, "website-flow")
        job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + run.id))
        self.tick(job)
        case = database.session.scalar(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id))
        preparation = deepcopy(case.report["step_evidence"][0])
        self.assertEqual(preparation["status"], "PASSED")
        self.assertGreaterEqual(preparation["duration_ms"], 0)
        self.assertEqual(case.stage, "INITIAL_BUILD")
        self.tick(job)
        database.session.refresh(case)
        waiting = deepcopy(case.report["step_evidence"][1])
        self.assertEqual(waiting["status"], "WAITING")
        self.assertEqual(waiting["wait_reason"], "MOCK_SCENARIO_PENDING")
        self.assertIsNone(waiting["completed_at"])
        self.tick(job)
        database.session.refresh(case)
        self.assertEqual(case.report["step_evidence"][1]["started_at"], waiting["started_at"])
        self.assertEqual(case.report["step_evidence"][1]["attempts"], 2)
        detail = self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json
        self.assertEqual(detail["summary"]["progress"]["completed"], 1)
        self.assertEqual(detail["summary"]["progress"]["total"], 28)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == case.customer_id))
        build.status = "FAILED"
        database.session.commit()
        self.tick(job)
        database.session.refresh(run)
        database.session.refresh(case)
        self.assertEqual((run.status, run.error), ("RESETTING", "ValueError"))
        self.assertEqual(case.report["step_evidence"][0], preparation)
        self.assertEqual(case.report["step_evidence"][1]["status"], "FAILED")
        self.assertEqual(case.report["step_evidence"][1]["started_at"], waiting["started_at"])
        detail = self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json
        self.assertEqual(detail["summary"]["progress"]["completed"], 2)
        self.assertEqual(detail["website"]["cases"][0]["step_evidence"][2]["status"], "NOT_RUN")
        self.assertEqual(detail["website"]["cleanup_step"]["status"], "WAITING")
        self.assertEqual(detail["website"]["cleanup_step"]["attempts"], 0)
        self.tick(job)
        detail = self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json
        diagnostic = detail["website"]["cases"][0]["build_diagnostics"][0]
        database.session.refresh(case)
        stored = case.report["build_diagnostics"][0]
        self.assertEqual((diagnostic["build_id"], diagnostic["status"]), (build.id, "FAILED"))
        self.assertEqual(
            json.loads(diagnostic["details_json"]), {key: value for key, value in stored.items() if key not in {"build_id", "status", "commit"}}
        )

    def test_actual_postgresql_cleanup_failure_rolls_back_case_then_retry_preserves_first_start_until_safe_cancelled_finish(self):
        parent = self.tick(self.begin(["website-flow"]))
        run = self.child(parent, "website-flow")
        job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + run.id))
        response = self.admin_client.post(f"/api/mock-websites/runs/{run.id}/cancel", json={"confirmed": True}, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.tick(job)
        database.session.refresh(run)
        started = run.report["cleanup_step"][0]["started_at"]
        database.session.execute(
            text(
                "CREATE FUNCTION reject_own_mock_reset() RETURNS trigger LANGUAGE plpgsql AS $$ "
                "BEGIN IF NEW.action = 'MOCK_CASE_RESET' THEN RAISE EXCEPTION 'OWN_MOCK_RESET_FAILURE'; "
                "END IF; RETURN NEW; END $$"
            )
        )
        database.session.execute(
            text("CREATE TRIGGER reject_own_mock_reset BEFORE INSERT ON audit_logs FOR EACH ROW EXECUTE FUNCTION reject_own_mock_reset()")
        )
        database.session.commit()
        sql_failures = []

        def record_failure(context):
            sql_failures.append(
                {
                    "own_trigger": "OWN_MOCK_RESET_FAILURE" in str(context.original_exception),
                    "sqlstate": getattr(context.original_exception, "sqlstate", None),
                }
            )

        event.listen(database.engine, "handle_error", record_failure)
        try:
            self.tick(job)
        finally:
            event.remove(database.engine, "handle_error", record_failure)
        self.assertEqual(sql_failures, [{"own_trigger": True, "sqlstate": "P0001"}])
        database.session.refresh(run)
        cleanup = run.report["cleanup_step"][0]
        self.assertEqual((run.status, run.active_slot), ("RESETTING", 1))
        self.assertEqual((cleanup["status"], cleanup["retry_count"], cleanup["error"]), ("RETRYING", 1, "ProgrammingError"))
        self.assertEqual(cleanup["started_at"], started)
        self.assertIsNone(cleanup["completed_at"])
        self.assertIsNone(run.completed_at)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MOCK_CASE_RESET").count(), 0)
        first = database.session.scalar(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id))
        self.assertEqual(first.stage, "RESET_DATABASE")
        detail = self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json
        self.assertEqual(detail["summary"]["status"], "RESETTING")
        self.assertIn("Wiederholung", detail["summary"]["progress"]["phase"])
        database.session.execute(text("DROP TRIGGER reject_own_mock_reset ON audit_logs"))
        database.session.execute(text("DROP FUNCTION reject_own_mock_reset()"))
        database.session.commit()
        for _ in range(6):
            self.tick(job)
            database.session.refresh(run)
            if run.active_slot is None:
                break
        self.assertIsNone(run.active_slot)
        self.assertEqual((run.status, run.error), ("FAILED", "ADMIN_CANCELLED"))
        cleanup = run.report["cleanup_step"][0]
        self.assertEqual((cleanup["status"], cleanup["retry_count"], cleanup["last_error"]), ("PASSED", 1, "ProgrammingError"))
        self.assertEqual(cleanup["started_at"], started)
        self.assertGreaterEqual(cleanup["duration_ms"], 0)
        self.assertIsNone(cleanup["error"])
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MOCK_CASE_RESET").count(), 2)
        self.assertEqual(database.session.query(Customer).count(), 0)
        self.assertEqual(self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json["summary"]["status"], "CANCELLED")

    def test_actual_phase_start_without_current_worker_lease_never_mutates_timing_or_creates_customer(self):
        parent = self.tick(self.begin(["website-flow"]))
        run = self.child(parent, "website-flow")
        case = database.session.scalar(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id))
        job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + run.id))
        original = deepcopy(case.report)
        g.job_envelope = {"id": job.id, "token": "f" * 32}
        try:
            with self.assertRaises(JobLeaseLost):
                start_case_step(case.id)
        finally:
            database.session.rollback()
            g.pop("job_envelope", None)
        database.session.refresh(case)
        self.assertEqual(case.report, original)
        self.assertEqual(database.session.query(Customer).count(), 0)
        self.tick(job)
        database.session.refresh(case)
        self.assertEqual(case.report["step_evidence"][0]["status"], "PASSED")
