import json

from sqlalchemy import select

from app.database import database
from app.interactive_reply import answer_interactive_question, recover_interactive_update
from app.interactive_review import inspect_interactive_build
from app.job_deferred import JobDeferred
from app.mock_browser_failures import BrowserStepFailure
from app.models import Customer, MockBrowserTask, MockRun, MockRunSite, PortalRequest, UpdateRequest, WebsiteBuild
from integration.interactive_reply_fixtures import InteractiveReplyCase


class InteractiveReplyCases(InteractiveReplyCase):
    def test_customer_question_pauses_same_run_and_manual_reply_resumes_without_incrementing_update_counter(self):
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
