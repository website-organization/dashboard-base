import json

from sqlalchemy import select

from app.database import database
from app.interactive_builds import admin_change_requests, completed_admin_changes, interactive_build
from app.interactive_reply import answer_interactive_question, recover_interactive_update
from app.interactive_review import inspect_interactive_build, review_interactive_build
from app.job_deferred import JobDeferred
from app.mock_browser_failures import BrowserStepFailure
from app.models import Customer, MockBrowserTask, MockRun, MockRunSite, PortalRequest, UpdateRequest, WebsiteBuild
from integration.interactive_reply_fixtures import InteractiveReplyCase


class InteractiveReplyCases(InteractiveReplyCase):
    def test_admin_question_pauses_instead_of_failing_customer_inventory_and_manual_reply_returns_to_initial_build(self):
        self.admin_question()
        review_interactive_build(self.case)
        self.assertEqual((self.case.stage, self.control()["status"], self.control()["updates"]), ("UPDATE_REPLY", "PAUSED", 0))
        self.assertEqual(self.case.report["reply"]["return_stage"], "INITIAL_BUILD")
        self.assertIsNone(self.run.error)
        reply = database.session.get(PortalRequest, self.submit_answer())
        answer_interactive_question(self.case)
        self.assertEqual((self.case.stage, self.case.report["update_request_id"]), ("INITIAL_BUILD", reply.update_request_id))
        self.assertEqual(self.case.report["view_evidence"][-1]["customer"]["category"], "DEMO_UPDATING")
        self.assertIn(reply.update_request_id, admin_change_requests(self.case))
        self.assertEqual(completed_admin_changes(self.case), [])
        completed = WebsiteBuild(customer_id=self.customer.id, update_request_id=reply.update_request_id, status="PUSHED", commit_sha="c" * 40)
        database.session.add(completed)
        database.session.commit()
        self.assertEqual(completed_admin_changes(self.case), [completed.id])
        self.assertEqual(interactive_build(self.case, self.customer, False).id, completed.id)
        self.assertEqual(self.control()["updates"], 0)

    def test_admin_question_during_initial_build_uses_existing_continue_reply_proof_and_resumes_initial_phase(self):
        self.admin_question("INITIAL_BUILD")
        inspect_interactive_build(self.case)
        self.assertEqual((self.case.stage, self.control()["status"]), ("UPDATE_REPLY", "PAUSED"))
        self.assertEqual(self.action(self.run, "continue").status_code, 200)
        with self.assertRaises(JobDeferred):
            answer_interactive_question(self.case)
        task = database.session.scalar(select(MockBrowserTask).where(MockBrowserTask.operation == "reply"))
        reply = database.session.get(PortalRequest, self.submit_answer())
        self.response(task)
        answer_interactive_question(self.case)
        self.assertEqual((self.case.stage, task.status), ("INITIAL_BUILD", "PASSED"))
        self.assertIn(reply.update_request_id, admin_change_requests(self.case))
        self.assertEqual((self.control()["admin_changes"], self.control()["updates"]), (0, 0))

    def test_customer_question_pauses_same_run_and_manual_reply_resumes_without_incrementing_update_counter(self):
        self.case.report = {**self.case.report, "reply": {"return_stage": "INITIAL_BUILD"}}
        self.question()
        inspect_interactive_build(self.case, updated=True)
        self.assertEqual((self.case.stage, self.control()["status"], self.control()["updates"]), ("UPDATE_REPLY", "PAUSED", 0))
        identifiers = (self.case.id, self.run.id, self.customer.id, self.build.id, self.portal.id, self.update.id)
        database.session.remove()
        self.case, self.run, self.customer, self.build, self.portal, self.update = (
            database.session.get(model, identifier)
            for model, identifier in zip((MockRunSite, MockRun, Customer, WebsiteBuild, PortalRequest, UpdateRequest), identifiers, strict=True)
        )
        answer_interactive_question(self.case)
        self.assertEqual(self.case.stage, "UPDATE_REPLY")
        reply_id = self.submit_answer()
        answer_interactive_question(self.case)
        reply = database.session.get(PortalRequest, reply_id)
        self.assertEqual((self.case.stage, self.case.report["update_request_id"]), ("UPDATED_BUILD", reply.update_request_id))
        self.assertEqual((self.control()["status"], self.control()["updates"]), ("RUNNING", 0))
        self.assertEqual(database.session.query(MockBrowserTask).count(), 0)

    def test_continue_requests_real_browser_reply_and_manual_answer_cannot_bypass_pending_proof(self):
        self.question()
        inspect_interactive_build(self.case, updated=True)
        self.assertEqual(self.action(self.run, "continue").status_code, 200)
        with self.assertRaises(JobDeferred):
            answer_interactive_question(self.case)
        task = database.session.scalar(select(MockBrowserTask).where(MockBrowserTask.operation == "reply"))
        request = json.loads((self.directory / "requests" / (task.id + ".json")).read_text())
        self.assertEqual(request["replyTo"], self.portal.id)
        self.assertEqual((request["caseId"], request["runId"]), (self.case.id, self.run.id))
        self.submit_answer()
        with self.assertRaises(JobDeferred):
            answer_interactive_question(self.case)
        self.assertEqual(self.case.stage, "UPDATE_REPLY")
        self.response(task)
        answer_interactive_question(self.case)
        self.assertEqual((self.case.stage, task.status), ("UPDATED_BUILD", "PASSED"))

    def test_technical_errors_and_unverified_layout_errors_are_not_misrepresented_as_customer_questions(self):
        for code in ["BROWSER_TASK_EXPIRED", "BROWSER_PROOF_IDENTITY_INVALID", "TEXT_CLIPPED", "LAYOUT_OVERFLOW"]:
            with self.subTest(code=code), self.assertRaises(BrowserStepFailure) as error:
                recover_interactive_update(self.case, self.build, "own-not-a-task-version", BrowserStepFailure(code))
            self.assertEqual(error.exception.code, code)
            self.assertIsNone(self.portal.question)
            self.assertEqual(self.case.stage, "UPDATED_BUILD")
