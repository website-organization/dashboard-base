from flask import g
from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.database import database
from app.interactive_actions import apply_interactive_action
from app.interactive_definition import interactive_control, interactive_slug
from app.interactive_lead import observe_interactive_lead
from app.interactive_start import begin_interactive_run
from app.interactive_state import interactive_permission, interactive_transition, save_interactive_control
from app.mock_run_access import guard_mock_lead
from app.mock_run_state import owned_run_site
from app.mock_setup import mock_catalog, verify_mock_setup
from app.models import Customer, Job, MockRun, MockRunSite, MockSite, Target
from integration.e2e_fixtures import E2EControlCase


class InteractiveControlCases(E2EControlCase):
    def setUp(self):
        super().setUp()
        self.setup_sites()

    def begin(self, key="f" * 32, mode="INTERACTIVE"):
        return begin_interactive_run(self.admin.id, {"request_key": key, "mode": mode, "confirmed": True})

    def case(self, run):
        return database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id)).one()

    def test_separate_fixture_preserves_standard_catalog_and_owns_only_its_case(self):
        standard = mock_catalog()
        run = self.begin()
        case = self.case(run)
        self.assertEqual(case.slug, interactive_slug)
        self.assertEqual(mock_catalog(), standard)
        self.assertEqual(len(standard["sites"]), 2)
        sites = list(database.session.scalars(select(MockSite).where(MockSite.slug != interactive_slug)))
        verify_mock_setup(sites)
        self.assertEqual(owned_run_site(case.id)[2].slug, interactive_slug)
        self.assertNotIn(owned_run_site(case.id)[2].freelancer_id, {site.freelancer_id for site in sites})

    def test_start_replay_does_not_duplicate_case_job_or_fixture(self):
        run = self.begin()
        for _ in range(3):
            self.assertEqual(self.begin().id, run.id)
        self.assertEqual(len(list(database.session.scalars(select(MockRun)))), 1)
        self.assertEqual(len(list(database.session.scalars(select(MockRunSite)))), 1)
        jobs = list(database.session.scalars(select(Job).where(Job.kind == "MOCK_RUN")))
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].payload, {"run_id": run.id})
        self.assertEqual(len(list(database.session.scalars(select(MockSite)))), 3)

    def test_conflicting_start_cannot_take_over_another_mode_or_active_run(self):
        run = self.begin()
        for key, mode in [("f" * 32, "AUTOMATIC"), ("a" * 32, "INTERACTIVE")]:
            with self.subTest(key=key, mode=mode), self.assertRaises(HTTPException) as raised:
                self.begin(key, mode)
            self.assertEqual(raised.exception.code, 409)
            database.session.rollback()
        self.assertEqual(database.session.get(MockRun, run.id).active_slot, 1)

    def test_pause_and_one_continue_survive_session_reload_and_stale_click_is_rejected(self):
        run = self.begin()
        case = self.case(run)
        interactive_transition(case, "LEAD")
        self.assertFalse(interactive_permission(case))
        identifier, case_id, actor_id = run.id, case.id, self.admin.id
        revision = interactive_control(run.report)["revision"]
        database.session.remove()
        run = database.session.get(MockRun, identifier)
        self.assertEqual(interactive_control(run.report)["status"], "PAUSED")
        body = {"confirmed": True, "revision": revision}
        apply_interactive_action(identifier, "continue", body, actor_id)
        case = database.session.get(MockRunSite, case_id)
        self.assertTrue(interactive_permission(case))
        with self.assertRaises(HTTPException) as raised:
            apply_interactive_action(identifier, "continue", body, actor_id)
        self.assertEqual(raised.exception.code, 409)
        database.session.rollback()
        observe_interactive_lead(case)
        self.assertEqual(case.stage, "INITIAL_BUILD")
        self.assertIsNone(interactive_control(run.report)["continue_revision"])

    def test_manual_lead_access_is_only_open_at_its_own_paused_lead_step(self):
        run = self.begin()
        case = self.case(run)
        site = database.session.get(MockSite, interactive_slug)
        target = database.session.get(Target, site.target_id)
        with self.assertRaises(HTTPException) as raised:
            guard_mock_lead(target)
        self.assertEqual(raised.exception.code, 409)
        database.session.rollback()
        interactive_transition(case, "LEAD")
        self.assertFalse(interactive_permission(case))
        guard_mock_lead(target)
        g.mock_case_id = case.id
        guard_mock_lead(target)
        g.pop("mock_case_id")
        save_interactive_control(run, status="CANCELLED")
        database.session.commit()
        with self.assertRaises(HTTPException):
            guard_mock_lead(target)

    def test_cancel_retains_fixture_and_data_until_explicit_cleanup(self):
        run = self.begin()
        case = self.case(run)
        site = database.session.get(MockSite, case.slug)
        customer = Customer(id="own-test", target_id=site.target_id, slug=site.slug)
        database.session.add(customer)
        database.session.flush()
        case.customer_id = customer.id
        database.session.commit()
        body = {"confirmed": True, "revision": interactive_control(run.report)["revision"]}
        apply_interactive_action(run.id, "cancel", body, self.admin.id)
        self.assertEqual(interactive_control(run.report)["status"], "CANCELLED")
        self.assertEqual(run.active_slot, 1)
        self.assertIsNotNone(database.session.get(Customer, customer.id))
        with self.assertRaises(HTTPException):
            interactive_transition(case, "INITIAL_BUILD")
        database.session.rollback()
        body["revision"] = interactive_control(run.report)["revision"]
        apply_interactive_action(run.id, "cleanup", body, self.admin.id)
        self.assertEqual(run.status, "RESETTING")
        self.assertEqual(interactive_control(run.report)["status"], "CLEANING")
