from werkzeug.exceptions import Conflict

from app.database import database
from app.interactive_access import guard_interactive_business
from app.interactive_completion import interactive_cleanup_result
from app.interactive_definition import interactive_control
from app.models import Job, PortalRequest, UpdateRequest
from integration.interactive_completion_fixtures import InteractiveCompletionCase


class InteractiveCompletionCases(InteractiveCompletionCase):
    def test_only_explicit_cleanup_after_verified_live_version_marks_result_passed_and_blocks_new_actions(self):
        self.ready_for_cleanup()
        before = self.interactive_status(self.run)
        self.assertEqual((before["status"], before["updates"]), ("PAUSED", 4))
        self.assertIsNone(self.run.completed_at)
        self.assertEqual(self.payment_page()["total"], 1)
        revision = before["revision"]
        self.assertEqual(self.action(self.run, "cleanup", revision).status_code, 200)
        control = interactive_control(self.run.report)
        self.assertEqual((self.run.status, control["status"], control["result"]), ("RESETTING", "CLEANING", "PASSED"))
        self.assertTrue(self.case.report["complete"])
        self.assertEqual(control["updates"], 4)
        self.assertIsNone(self.run.completed_at)
        self.assertEqual(self.payment_page()["total"], 1)
        self.assertEqual(self.action(self.run, "cleanup", revision).status_code, 409)
        self.assertEqual(self.action(self.run, "continue").status_code, 409)
        with self.assertRaises(Conflict):
            guard_interactive_business(self.customer)
        self.assertTrue(any(event["event"] == "INTERACTIVE_FINISHED" for event in control["events"]))

    def test_cleanup_of_first_verified_live_page_without_prompt_updates_is_successful(self):
        self.ready_for_cleanup(updates=0)
        self.assertEqual(self.action(self.run, "cleanup").status_code, 200)
        self.assertEqual(interactive_control(self.run.report)["result"], "PASSED")

    def test_cleanup_during_build_remains_cancelled_and_never_reports_a_completed_business_flow(self):
        self.ready_for_cleanup()
        self.case.stage = "UPDATED_BUILD"
        database.session.commit()
        self.assertEqual(self.action(self.run, "cleanup").status_code, 200)
        self.assertEqual(interactive_control(self.run.report)["result"], "CANCELLED")
        self.assertFalse(self.case.report.get("complete", False))

    def test_cleanup_with_unobserved_customer_prompt_remains_cancelled(self):
        self.ready_for_cleanup()
        update = UpdateRequest(customer_id=self.customer.id, message_id="own-unobserved-cleanup", content="Own pending change")
        database.session.add(update)
        database.session.flush()
        database.session.add(
            PortalRequest(
                customer_id=self.customer.id, update_request_id=update.id, request_key="e" * 32, prompt=update.content, content_sha256="f" * 64
            )
        )
        database.session.commit()
        self.assertEqual(self.action(self.run, "cleanup").status_code, 200)
        self.assertEqual(interactive_control(self.run.report)["result"], "CANCELLED")

    def test_cleanup_with_active_owned_business_job_remains_cancelled(self):
        self.ready_for_cleanup()
        database.session.add(Job(kind="BUILD", payload={"build_id": self.build.id}, status="PENDING", deduplication_key="own-pending-cleanup"))
        database.session.commit()
        self.assertEqual(self.action(self.run, "cleanup").status_code, 200)
        self.assertEqual(interactive_control(self.run.report)["result"], "CANCELLED")

    def test_invalid_current_live_browser_proof_fails_report_without_preventing_cleanup(self):
        task = self.ready_for_cleanup()
        task.proof = {**task.proof, "runId": "f" * 32}
        database.session.commit()
        self.assertEqual(self.action(self.run, "cleanup").status_code, 200)
        self.assertEqual((self.run.status, interactive_control(self.run.report)["result"]), ("RESETTING", "FAILED"))
        self.assertEqual(self.run.error, "BROWSER_EVIDENCE_INCOMPLETE")

    def test_explicit_cancelled_result_is_preserved_when_cleaning_valid_last_live_state(self):
        self.ready_for_cleanup()
        self.assertEqual(self.action(self.run, "cancel").status_code, 200)
        self.assertEqual(self.action(self.run, "cleanup").status_code, 200)
        self.assertEqual(interactive_control(self.run.report)["result"], "CANCELLED")

    def test_incomplete_current_publication_never_prevents_explicit_cleanup_or_manufactures_a_passed_result(self):
        self.ready_for_cleanup()
        for selected in [None, {}, {"build_id": self.build.id}, {"build_id": self.build.id, "publication": {}}]:
            with self.subTest(selected=selected):
                self.case.report = {**self.case.report, "updated": selected}
                self.assertEqual(interactive_cleanup_result(self.run, self.case), "CANCELLED")
        database.session.commit()
        self.assertEqual(self.action(self.run, "cleanup").status_code, 200)
        self.assertEqual(interactive_control(self.run.report)["result"], "CANCELLED")
