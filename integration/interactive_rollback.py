from datetime import UTC, datetime
from unittest.mock import patch

from app.build_progress import JobLeaseLost
from app.database import database
from app.interactive_browser import require_completed_browser_tasks
from app.interactive_definition import interactive_control
from app.interactive_reply import answer_interactive_question, observe_update_question, recover_interactive_update
from app.mock_browser_failures import BrowserStepFailure
from app.mock_reset_evidence import build_reset_evidence
from app.mock_reset_source import own_source_versions
from app.models import PortalRequest, UpdateRequest, WebsiteBuild
from app.update_rollback import rollback_portal_update
from app.website_build import runner_options
from app.website_publication import PublicationUnavailable
from app.website_repository import website_repository
from integration.interactive_rollback_fixtures import InteractiveRollbackCase


class ActualInteractiveRollbackCases(InteractiveRollbackCase):
    def test_restart_after_verified_restore_before_question_resumes_without_duplicate_commit(self):
        build = database.session.get(WebsiteBuild, self.progress.build_id)
        with patch("app.update_rollback.wait_for_customer", side_effect=JobLeaseLost()), self.assertRaises(JobLeaseLost):
            recover_interactive_update(self.case, build, self.version, BrowserStepFailure("TEXT_CLIPPED"))
        self.assertEqual(build.review["recovery"]["state"], "RESTORED")
        self.assertEqual(self.preview.read_bytes(), self.before)
        self.assertIsNone(self.portal.question)
        commit = self.source.git(self.source.remote, "rev-parse", "main")
        with patch("app.update_rollback.published_website", return_value=None), self.assertRaises(PublicationUnavailable):
            observe_update_question(self.case)
        self.assertIsNone(self.portal.question)
        database.session.expire_all()
        self.assertTrue(observe_update_question(self.case))
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), commit)
        self.assertEqual((self.case.stage, interactive_control(self.run.report)["status"]), ("UPDATE_REPLY", "PAUSED"))
        self.assertIn("zurückgenommen", self.portal.question)

    def test_rejected_layout_restores_real_source_and_publication_keeps_failed_proof_and_continues_same_run(self):
        previous_proof = dict(self.task.proof)
        build = database.session.get(WebsiteBuild, self.progress.build_id)
        recover_interactive_update(self.case, build, self.version, BrowserStepFailure("TEXT_CLIPPED"))
        self.assertEqual(self.preview.read_bytes(), self.before)
        self.assertEqual((self.case.stage, interactive_control(self.run.report)["status"]), ("UPDATE_REPLY", "PAUSED"))
        self.assertEqual((self.task.status, self.task.proof), ("FAILED", previous_proof))
        self.assertEqual(interactive_control(self.run.report)["updates"], 0)
        self.assertIsNone(self.run.error)
        self.assertTrue(any(event["event"] == "UPDATE_ROLLED_BACK" for event in interactive_control(self.run.report)["events"]))
        recovery = build.review["recovery"]
        with website_repository(self.customer.slug, **runner_options()) as repository:
            trees, commits = own_source_versions(repository, self.customer.id)
        self.assertIn(recovery["commit"], commits)
        self.assertIn(recovery["publication"]["source_tree"], trees)
        evidence = next(item for item in build_reset_evidence(self.customer.id) if item["build_id"] == build.id)
        self.assertEqual(evidence["recovery"], {key: value for key, value in recovery.items() if key != "token"})
        with self.assertRaisesRegex(ValueError, "Browsernachweise"):
            require_completed_browser_tasks(self.case)
        csrf = self.login_portal()
        response = self.client.post(
            "/portal/updates",
            data={"csrf_token": csrf, "request_key": "e" * 32, "prompt": "Bitte Scrollen und alle Inhalte erhalten", "reply_to": str(self.portal.id)},
        )
        self.assertEqual(response.status_code, 202)
        reply = database.session.get(PortalRequest, response.json["id"])
        answer_interactive_question(self.case)
        self.assertEqual((self.case.stage, self.case.report["update_request_id"]), ("UPDATED_BUILD", reply.update_request_id))
        self.assertEqual(database.session.get(UpdateRequest, build.update_request_id).status, "ANSWERED")
        self.assertEqual(rollback_portal_update(build.id, self.case.report["recovered_updates"][0]["failure"])["state"], "RESTORED")
        self.assertEqual(database.session.get(UpdateRequest, build.update_request_id).status, "ANSWERED")
        completed = WebsiteBuild(customer_id=self.customer.id, update_request_id=reply.update_request_id, status="PUSHED", commit_sha="c" * 40)
        database.session.add(completed)
        database.session.flush()
        self.case.report = {**self.case.report, "completed_update_builds": [completed.id]}
        database.session.commit()
        receipts = require_completed_browser_tasks(self.case)
        self.assertEqual([item["task_id"] for item in receipts], [self.task.id])
        original = build.review["recovery"]
        build.review = {**build.review, "recovery": {**original, "state": "RESTORING"}}
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "Browsernachweise"):
            require_completed_browser_tasks(self.case)
        branch = {
            "result": "PASSED",
            "cleaned_at": datetime.now(UTC).isoformat(),
            "report": {"complete": True, "recovered_browser_proofs": receipts},
        }
        self.run.report = {**self.run.report, "interactive": {**interactive_control(self.run.report), "branches": [branch]}}
        self.case.report = {}
        database.session.commit()
        self.assertEqual(require_completed_browser_tasks(self.case), [])
        original_proof = dict(self.task.proof)
        self.task.proof = {**self.task.proof, "checks": ["desktop_layout"]}
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "Browsernachweise"):
            require_completed_browser_tasks(self.case)
        self.task.proof = original_proof
        branch["result"] = "FAILED"
        self.run.report = {**self.run.report, "interactive": {**interactive_control(self.run.report), "branches": [branch]}}
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "Browsernachweise"):
            require_completed_browser_tasks(self.case)
