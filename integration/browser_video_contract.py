import base64
import json
from datetime import UTC, datetime
from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser import run_browser_step
from app.mock_run_prepare import prepare_case
from app.mock_run_state import begin_mock_run
from app.mock_step_runtime import start_case_step
from app.models import MockBrowserTask, MockRun, MockRunSite
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualBrowserVideoContractCases(E2ESequenceCase):
    def prepared(self, legacy=False):
        run = begin_mock_run(self.admin.id, "c" * 32, scenario="website-update-flow")
        if legacy:
            run.report = {name: value for name, value in run.report.items() if name != "video_evidence_version"}
            database.session.commit()
        case = database.session.scalar(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id).limit(1))
        start_case_step(case.id)
        prepare_case(case)
        return run, case

    def legacy_proof(self, run, task):
        image = BytesIO()
        Image.new("RGB", (1440, 600), "white").save(image, "JPEG")
        return {
            "id": task.id,
            "runId": run.id,
            "caseId": task.case_id,
            "operation": task.operation,
            "version": task.version,
            "status": "PASSED",
            "checkedAt": datetime.now(UTC).isoformat(),
            "checks": ["actual_portal_update_submitted", "actual_portal_image_uploaded"],
            "images": [{"name": "portal-update-requested", "content": base64.b64encode(image.getvalue()).decode()}],
            "error": None,
        }

    def test_new_run_persists_video_contract_and_repeated_native_request_cannot_downgrade_to_image_only_success(self):
        run, case = self.prepared()
        self.assertIs(type(run.report["video_evidence_version"]), int)
        self.assertEqual(run.report["video_evidence_version"], 1)
        version = "1:" + "a" * 40 + ":1"
        original = None
        for _ in range(2):
            with self.assertRaises(JobDeferred):
                run_browser_step(case.id, "update", version)
            task = database.session.query(MockBrowserTask).one()
            path = self.directory / "requests" / (task.id + ".json")
            content = path.read_bytes()
            self.assertIs(json.loads(content)["videoRequired"], True)
            if original is not None:
                self.assertEqual(content, original)
            original = content
        self.assertEqual(begin_mock_run(self.admin.id, "c" * 32, scenario="website-update-flow").report["video_evidence_version"], 1)
        response = self.directory / "responses" / (task.id + ".json")
        response.write_text(json.dumps(self.legacy_proof(run, task)))
        response.chmod(0o600)
        with self.assertRaises(ValueError):
            run_browser_step(case.id, "update", version)
        database.session.rollback()
        task = database.session.get(MockBrowserTask, task.id)
        self.assertEqual(task.status, "FAILED")
        self.assertEqual(task.proof, {"error": "BROWSER_PROOF_INCOMPLETE"})
        self.assertEqual(path.read_bytes(), original)

    def test_persisted_legacy_run_and_native_image_proof_replay_remain_unchanged_after_new_video_contract(self):
        run, case = self.prepared(legacy=True)
        version = "1:" + "a" * 40 + ":1"
        with self.assertRaises(JobDeferred):
            run_browser_step(case.id, "update", version)
        task = database.session.query(MockBrowserTask).one()
        path = self.directory / "requests" / (task.id + ".json")
        self.assertNotIn("videoRequired", json.loads(path.read_text()))
        proof = self.legacy_proof(run, task)
        response = self.directory / "responses" / (task.id + ".json")
        response.write_text(json.dumps(proof))
        response.chmod(0o600)
        self.assertEqual(run_browser_step(case.id, "update", version), proof)
        response.unlink()
        self.assertFalse(path.exists())
        self.assertEqual(run_browser_step(case.id, "update", version), proof)
        replay = begin_mock_run(self.admin.id, "c" * 32, scenario="website-update-flow")
        self.assertEqual(replay.id, run.id)
        self.assertNotIn("video_evidence_version", replay.report)
        self.assertEqual(database.session.query(MockRun).count(), 1)
        self.assertEqual(database.session.query(MockBrowserTask).count(), 1)
