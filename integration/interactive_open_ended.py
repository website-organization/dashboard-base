from unittest.mock import patch

from sqlalchemy import select

from app.database import database
from app.interactive_access import guard_interactive_business
from app.interactive_definition import interactive_control
from app.interactive_portal import request_interactive_update
from app.interactive_state import save_interactive_control
from app.job_deferred import JobDeferred
from app.models import MockBrowserTask, MockRun, MockRunSite, PortalRequest, UpdateRequest
from integration.interactive_browser_fixtures import InteractiveBrowserCase


class InteractiveOpenEndedCases(InteractiveBrowserCase):
    def waiting(self, count, mode="INTERACTIVE"):
        self.case.stage = self.run.stage = "UPDATE"
        self.case.report = {**self.case.report, "update_baseline_id": 0}
        save_interactive_control(self.run, updates=count, mode=mode, status="RUNNING", continue_revision=None)
        database.session.commit()

    def test_first_fourth_and_later_interactive_updates_keep_same_run_open_without_automatic_completion(self):
        for count in [0, 1, 2, 3, 4, 12]:
            with self.subTest(completed_updates=count):
                self.waiting(count)
                for _ in range(2):
                    request_interactive_update(self.case)
                self.assertEqual((self.case.stage, self.run.stage), ("UPDATE", "UPDATE"))
                self.assertEqual((self.run.active_slot, interactive_control(self.run.report)["status"]), (1, "PAUSED"))
                self.assertEqual(interactive_control(self.run.report)["updates"], count)
                self.assertIsNone(self.run.completed_at)
                self.assertFalse(self.case.report.get("complete", False))
                guard_interactive_business(self.customer)
                self.assertEqual(database.session.query(MockRun).count(), 1)
                self.assertEqual(database.session.query(MockRunSite).count(), 1)
        self.assertFalse(any(event["event"] == "BRANCH_PASSED" for event in interactive_control(self.run.report)["events"]))

    def test_fourth_update_pause_survives_new_database_session_and_continue_requests_exact_next_browser_action_once(self):
        self.waiting(4)
        request_interactive_update(self.case)
        selected = self.interactive_status(self.run)
        run_id, case_id, build_id = self.run.id, self.case.id, self.build.id
        database.session.remove()
        self.run, self.case = database.session.get(MockRun, run_id), database.session.get(MockRunSite, case_id)
        self.assertEqual(self.interactive_status(self.run), selected)
        revision = selected["revision"]
        self.assertEqual(self.action(self.run, "continue", revision).status_code, 200)
        self.assertEqual(self.action(self.run, "continue", revision).status_code, 409)
        with self.assertRaises(JobDeferred):
            request_interactive_update(self.case)
        tasks = list(database.session.scalars(select(MockBrowserTask)))
        self.assertEqual(len(tasks), 1)
        self.assertEqual((tasks[0].operation, tasks[0].version), ("update", f"{build_id}:" + "a" * 40 + ":1"))
        self.assertEqual((self.case.stage, interactive_control(self.run.report)["updates"]), ("UPDATE", 4))

    def test_manual_next_prompt_after_four_updates_advances_same_run_without_manufacturing_an_extra_browser_action(self):
        self.waiting(4)
        request_interactive_update(self.case)
        update = UpdateRequest(customer_id=self.customer.id, message_id="own-fifth-prompt", content="Own fifth requested change")
        database.session.add(update)
        database.session.flush()
        database.session.add(
            PortalRequest(
                customer_id=self.customer.id, update_request_id=update.id, request_key="c" * 32, prompt=update.content, content_sha256="d" * 64
            )
        )
        database.session.commit()
        with patch("app.interactive_state.interactive_view_evidence", return_value=None):
            request_interactive_update(self.case)
        self.assertEqual((self.case.stage, self.case.report["update_request_id"]), ("UPDATED_BUILD", update.id))
        self.assertEqual(interactive_control(self.run.report)["updates"], 4)
        self.assertEqual(database.session.query(MockBrowserTask).count(), 0)

    def test_automatic_mode_still_finishes_after_exactly_three_updates(self):
        self.waiting(3, "AUTOMATIC")
        with patch("app.interactive_portal.interactive_transition") as transition:
            request_interactive_update(self.case)
        transition.assert_called_once_with(self.case, "COMPLETE", complete=True)
        self.assertEqual(database.session.query(MockBrowserTask).count(), 0)
