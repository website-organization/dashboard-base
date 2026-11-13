from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.database import database
from app.interactive_access import guard_interactive_business
from app.interactive_definition import interactive_control
from app.interactive_state import interactive_transition
from app.models import Customer, LeadDecision, MockRunSite, MockSite, Target
from integration.interactive_fixtures import InteractiveCase


class InteractiveLifecycleCases(InteractiveCase):
    def test_cleanup_ci_failure_cannot_be_cleared_by_starting_the_next_automatic_branch(self):
        run = self.start_interactive("AUTOMATIC")
        case = self.interactive_case(run)
        for _ in range(12):
            if case.stage == "RESET_COMPLETE":
                break
            self.advance_interactive(run)
        self.assertEqual(case.stage, "RESET_COMPLETE")
        self.assertEqual(interactive_control(run.report)["branch_index"], 0)
        run.error = "MOCK_WEBSITE_CI_FAILED"
        case.report = {**case.report, "reset_ci": {"failed_commits": ["a" * 40]}}
        database.session.commit()
        self.advance_interactive(run)
        control = interactive_control(run.report)
        self.assertIsNone(run.active_slot)
        self.assertEqual((run.status, control["status"]), ("FAILED", "FAILED"))
        self.assertEqual((run.error, control["branch_index"]), ("MOCK_WEBSITE_CI_FAILED", 0))
        self.assertEqual(control["branches"][0]["result"], "FAILED")
        self.assertEqual(control["branches"][0]["report"]["reset_ci"]["failed_commits"], ["a" * 40])
        self.assertFalse(any(event["event"] == "NEXT_AUTOMATIC_BRANCH" for event in control["events"]))

    def test_unknown_stage_in_automatic_mode_fails_and_still_cleans_its_own_data(self):
        run = self.start_interactive("AUTOMATIC")
        case = self.interactive_case(run)
        case.stage = "INVALID_OWN_FIXTURE"
        database.session.commit()
        self.advance_interactive(run)
        self.assertEqual((run.status, interactive_control(run.report)["status"]), ("RESETTING", "CLEANING"))
        self.assertEqual(run.error, "ValueError")
        error = self.interactive_status(run)["error"]
        self.assertIn("Unbekannte interaktive Testetappe", error)
        for _ in range(4):
            if run.active_slot is None:
                break
            self.advance_interactive(run)
        self.assertIsNone(run.active_slot)
        self.assertEqual((run.status, interactive_control(run.report)["status"]), ("FAILED", "FAILED"))
        self.assertEqual(interactive_control(run.report)["cleanup_status"], "PASSED")
        self.assertEqual(list(database.session.scalars(select(Customer))), [])
        self.assertEqual(list(database.session.scalars(select(LeadDecision))), [])
        self.assertEqual(case.stage, "RESET_COMPLETE")

    def test_illegal_transition_preserves_phase_and_does_not_manufacture_success_events(self):
        run = self.start_interactive()
        case = self.interactive_case(run)
        before = dict(run.report)
        for stage in ["LIVE", "COMPLETE", "UPDATED_ACCEPT", "UNKNOWN"]:
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                interactive_transition(case, stage)
            database.session.rollback()
            self.assertEqual(case.stage, "PREPARE")
            self.assertEqual(run.report, before)

    def test_cleanup_closes_customer_business_actions_while_preserving_readable_data(self):
        run = self.start_interactive()
        self.advance_interactive(run)
        self.advance_interactive(run)
        self.assertEqual(self.action(run, "continue").status_code, 200)
        self.advance_interactive(run)
        case = self.interactive_case(run)
        customer = database.session.get(Customer, case.customer_id)
        guard_interactive_business(customer)
        database.session.rollback()
        response = self.action(run, "cleanup")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["role"], "SYSTEM")
        self.assertIn("werden bereinigt", response.json["title"])
        with self.assertRaises(HTTPException) as raised:
            guard_interactive_business(customer)
        self.assertEqual(raised.exception.code, 409)
        database.session.rollback()
        self.assertIsNotNone(database.session.get(Customer, customer.id))
        self.assertEqual(database.session.get(MockRunSite, case.id).customer_id, customer.id)
        site = database.session.get(MockSite, case.slug)
        self.assertEqual(database.session.get(Target, site.target_id).telephone_status, "EMAIL_APPROVED")
