import base64
import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import patch

from PIL import Image
from sqlalchemy import select

from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser import run_browser_step
from app.mock_browser_failures import BrowserStepFailure
from app.mock_run_prepare import prepare_case
from app.mock_run_state import begin_mock_run
from app.mock_step_runtime import start_case_step
from app.models import Job, MockBrowserTask, MockRunSite
from integration.website_scenario_fixtures import WebsiteScenarioCase


class ActualBrowserProofDiagnosticCases(WebsiteScenarioCase):
    def prepared(self):
        run = begin_mock_run(self.admin.id, "d" * 32, scenario="website-update-flow")
        case = database.session.scalar(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id).limit(1))
        start_case_step(case.id)
        prepare_case(case)
        return run, case

    def native_failure(self, run, task):
        return {
            "id": task.id,
            "runId": run.id,
            "caseId": task.case_id,
            "operation": task.operation,
            "version": task.version,
            "status": "FAILED",
            "checkedAt": datetime.now(UTC).isoformat(),
            "checks": [],
            "images": [],
            "error": "DOMAIN_DNS_REQUEST_REJECTED",
        }

    def pending(self, case, version):
        with self.assertRaises(JobDeferred):
            run_browser_step(case.id, "update", version)
        return database.session.scalar(select(MockBrowserTask).where(MockBrowserTask.case_id == case.id, MockBrowserTask.version == version))

    def test_actual_rejected_native_proof_keeps_exact_bounded_reason_in_database_report_and_replay_without_private_payload(self):
        run, case = self.prepared()
        image = BytesIO()
        Image.new("RGB", (11, 12), "white").save(image, "JPEG")
        invalid = [
            ({"private": "own-private-secret"}, "BROWSER_PROOF_FIELDS_INVALID"),
            ({"caseId": case.id + 1}, "BROWSER_PROOF_IDENTITY_INVALID"),
            ({"checkedAt": "2000-01-01T00:00:00+00:00"}, "BROWSER_PROOF_TIME_INVALID"),
            ({"checks": ["actual_portal_image_uploaded"] * 2}, "BROWSER_PROOF_CHECKS_INVALID"),
            (
                {"images": [{"name": "portal-update-requested", "content": base64.b64encode(image.getvalue()).decode()}]},
                "BROWSER_PROOF_IMAGE_INVALID",
            ),
            (None, "BROWSER_PROOF_INVALID"),
        ]
        for index, (change, code) in enumerate(invalid, 1):
            with self.subTest(reason=code):
                version = "1:" + "a" * 40 + ":" + str(index)
                task = self.pending(case, version)
                response = self.directory / "responses" / (task.id + ".json")
                response.write_text(json.dumps({**self.native_failure(run, task), **change}) if change is not None else "{own-private-secret")
                response.chmod(0o600)
                with self.assertRaises(BrowserStepFailure) as failure:
                    run_browser_step(case.id, "update", version)
                self.assertEqual(failure.exception.code, code)
                database.session.rollback()
                database.session.refresh(task)
                self.assertEqual((task.status, task.proof), ("FAILED", {"error": code}))
                with self.assertRaises(BrowserStepFailure) as replay:
                    run_browser_step(case.id, "update", version)
                self.assertEqual(replay.exception.code, code)
                self.assertEqual(database.session.query(MockBrowserTask).count(), index)
                detail = self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json
                check = detail["website"]["cases"][0]["browser_checks"][-1]
                self.assertEqual(check, {"operation": "update", "status": "FAILED", "checked_at": None, "checks": [], "error": code})
                self.assertNotIn("own-private-secret", json.dumps(detail))

    def test_actual_native_failure_is_preserved_verbatim_and_same_reason_survives_repeated_step(self):
        run, case = self.prepared()
        version = "1:" + "a" * 40 + ":1"
        task = self.pending(case, version)
        proof = self.native_failure(run, task)
        response = self.directory / "responses" / (task.id + ".json")
        response.write_text(json.dumps(proof))
        response.chmod(0o600)
        for replay in [False, True]:
            with self.subTest(replay=replay), self.assertRaises(BrowserStepFailure) as failure:
                run_browser_step(case.id, "update", version)
            self.assertEqual(failure.exception.code, proof["error"])
            database.session.rollback()
            database.session.refresh(task)
            self.assertEqual((task.status, task.proof), ("FAILED", proof))

    def test_actual_linked_unprotected_or_expired_task_fails_closed_with_recorded_reason_without_reading_private_file(self):
        run, case = self.prepared()
        protected = self.directory / "own-protected-response"
        protected.write_bytes(b"Own protected bytes must never become a browser proof")
        for index, code in enumerate(["BROWSER_PROOF_FILE_LINKED", "BROWSER_PROOF_FILE_INVALID", "BROWSER_TASK_EXPIRED"], 1):
            with self.subTest(reason=code):
                version = "1:" + "a" * 40 + ":" + str(index)
                task = self.pending(case, version)
                response = self.directory / "responses" / (task.id + ".json")
                if code.endswith("LINKED"):
                    response.symlink_to(protected)
                elif code.endswith("INVALID"):
                    response.write_bytes(protected.read_bytes())
                    response.chmod(0o644)
                else:
                    task.expires_at = datetime.now(UTC) - timedelta(seconds=1)
                    database.session.commit()
                with self.assertRaises(BrowserStepFailure) as failure:
                    run_browser_step(case.id, "update", version)
                self.assertEqual(failure.exception.code, code)
                database.session.rollback()
                database.session.refresh(task)
                self.assertEqual((task.status, task.proof), ("FAILED", {"error": code}))
                self.assertEqual(protected.read_bytes(), b"Own protected bytes must never become a browser proof")
        self.assertEqual(run.status, "RUNNING")

    def test_actual_worker_persists_browser_failure_code_on_own_phase_before_cleanup_without_fabricating_future_success(self):
        parent = self.tick(self.begin(["website-update-flow"]))
        run = self.child(parent, "website-update-flow")
        job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + run.id))
        self.tick(job)
        with patch("app.mock_run_dispatch.steps", {"INITIAL_BUILD": lambda case: self.browser_failure()}):
            self.tick(job)
        database.session.refresh(run)
        self.assertEqual((run.status, run.error), ("RESETTING", "BROWSER_PROOF_IMAGE_INVALID"))
        detail = self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json
        first = detail["website"]["cases"][0]
        self.assertEqual((first["step_evidence"][1]["status"], first["step_evidence"][1]["error"]), ("FAILED", run.error))
        self.assertTrue(all(step["status"] == "NOT_RUN" for step in first["step_evidence"][2:]))
        self.assertEqual(detail["website"]["cleanup_step"]["status"], "WAITING")

    def browser_failure(self):
        raise BrowserStepFailure("BROWSER_PROOF_IMAGE_INVALID")
