from sqlalchemy import select

from app.database import database
from app.e2e_scenarios import scenario_unavailable
from app.interactive_definition import interactive_control
from app.models import Customer, Job, LeadDecision, MockRun, MockSite, Target, User
from app.security import decrypt_password
from integration.interactive_fixtures import InteractiveCase


class InteractiveApiCases(InteractiveCase):
    def test_interactive_fixture_does_not_disable_standard_scenarios_or_accept_legacy_controls(self):
        run = self.start_interactive()
        self.assertIsNone(scenario_unavailable("website-flow"))
        response = self.admin_client.post(
            "/api/mock-websites/runs",
            json={"request_key": run.request_key, "confirmed": True},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 409)
        response = self.admin_client.post("/api/mock-websites/runs/" + run.id + "/cancel", json={"confirmed": True}, headers=self.headers)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(run.status, "QUEUED")
        self.assertEqual(self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).status_code, 404)

    def test_endpoints_require_admin_csrf_confirmation_and_valid_mode(self):
        for client, expected in [(self.client, 401), (self.freelancer_client, 403)]:
            self.assertEqual(client.get("/api/interactive-tests/runs").status_code, expected)
        body = {"request_key": "f" * 32, "mode": "INTERACTIVE", "confirmed": True}
        self.assertEqual(self.admin_client.post("/api/interactive-tests/runs", json=body).status_code, 403)
        for changes in [{"confirmed": False}, {"mode": "UNKNOWN"}, {"mode": []}, {"request_key": "invalid"}]:
            with self.subTest(changes=changes):
                response = self.admin_client.post("/api/interactive-tests/runs", json={**body, **changes}, headers=self.headers)
                self.assertEqual(response.status_code, 400, response.json)
        self.assertEqual(list(database.session.scalars(select(MockRun))), [])

    def test_worker_pauses_manual_rejection_is_observed_and_explicit_cleanup_preserves_report(self):
        run = self.start_interactive()
        self.advance_interactive(run)
        self.advance_interactive(run)
        selected = self.interactive_status(run)
        self.assertEqual((selected["stage"], selected["status"]), ("LEAD", "PAUSED"))
        site = database.session.get(MockSite, self.interactive_case(run).slug)
        freelancer_id = site.freelancer_id
        user = database.session.get(User, site.freelancer_id)
        manual = self.application.test_client()
        response = manual.post("/api/login", json={"username": user.username, "password": decrypt_password(user)})
        response = manual.post(
            f"/api/leads/{site.target_id}/status",
            json={"status": "REJECTED", "revision": 0},
            headers={"X-CSRF-Token": response.json["csrf_token"]},
        )
        self.assertEqual(response.status_code, 200, response.json)
        self.advance_interactive(run)
        selected = self.interactive_status(run)
        self.assertEqual(selected["status"], "REJECTED")
        self.assertEqual(selected["title"], "Lead abgelehnt – Fachlicher Durchlauf beendet")
        self.assertEqual(selected["role"], "SYSTEM")
        self.assertFalse(selected["cleaned"])
        self.assertEqual(database.session.get(Target, site.target_id).telephone_status, "REJECTED")
        self.assertEqual(list(database.session.scalars(select(Customer))), [])
        self.assertEqual(self.action(run, "cleanup").status_code, 200)
        for _ in range(4):
            if self.interactive_status(run)["cleaned"]:
                break
            self.advance_interactive(run)
        selected = self.interactive_status(run)
        self.assertTrue(selected["cleaned"])
        self.assertEqual(selected["cleanup_status"], "PASSED")
        self.assertIsNone(database.session.get(User, freelancer_id))
        self.assertIsNone(database.session.get(MockSite, site.slug).freelancer_id)
        self.assertEqual(selected["status"], "REJECTED")
        self.assertEqual(database.session.get(Target, site.target_id).telephone_status, "NOT_CALLED")
        self.assertEqual(selected["title"], "Testdaten und Veröffentlichungen bereinigt")
        self.assertEqual(list(database.session.scalars(select(LeadDecision))), [])
        download = self.admin_client.get(selected["report_url"])
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.json["control"]["branches"][0]["report"]["lead_result"], "REJECTED")
        self.assertEqual(download.json["browser_checks"], [])
        self.assertEqual(self.client.get(selected["report_url"]).status_code, 401)

    def test_continue_creates_real_consent_customer_and_single_build_job(self):
        run = self.start_interactive()
        self.advance_interactive(run)
        self.advance_interactive(run)
        revision = self.interactive_status(run)["revision"]
        self.assertEqual(self.action(run, "continue", revision).status_code, 200)
        self.assertEqual(self.action(run, "continue", revision).status_code, 409)
        self.advance_interactive(run)
        case = self.interactive_case(run)
        customer = database.session.get(Customer, case.customer_id)
        target = database.session.get(Target, customer.target_id)
        self.assertEqual(case.stage, "INITIAL_BUILD")
        self.assertEqual(case.report["view_evidence"][0]["customer"]["category"], "DEMO_PREPARING")
        inventory = self.admin_client.get("/api/admin/customers", query_string={"search": case.slug})
        self.assertEqual(inventory.status_code, 200)
        self.assertEqual([item["category"] for item in inventory.json["items"]], ["DEMO_PREPARING"])
        self.assertEqual(target.telephone_status, "EMAIL_APPROVED")
        self.assertTrue(target.email_approved)
        self.assertIsNotNone(target.consent_at)
        jobs = list(database.session.scalars(select(Job).where(Job.kind == "BUILD")))
        self.assertEqual(len(jobs), 1)
        decisions = list(database.session.scalars(select(LeadDecision)))
        self.assertEqual(len(decisions), 1)
        self.assertEqual(decisions[0].target_id, target.id)

    def test_automatic_rejections_are_independent_real_decisions_and_cleaned_before_positive_branch(self):
        run = self.start_interactive("AUTOMATIC")
        for _ in range(15):
            control = interactive_control(run.report)
            if control["branch_index"] == 2:
                break
            self.advance_interactive(run)
        control = interactive_control(run.report)
        self.assertEqual(control["branch_index"], 2)
        self.assertEqual([value["branch"] for value in control["branches"]], ["NOT_SUITABLE", "REJECTED"])
        self.assertEqual([value["result"] for value in control["branches"]], ["REJECTED", "REJECTED"])
        self.assertEqual([value["updates"] for value in control["branches"]], [0, 0])
        self.assertEqual([value["report"]["lead_result"] for value in control["branches"]], ["NOT_SUITABLE", "REJECTED"])
        self.assertEqual(list(database.session.scalars(select(Customer))), [])
        self.assertEqual(list(database.session.scalars(select(LeadDecision))), [])
        self.assertIsNotNone(run.active_slot)
        history = self.admin_client.get("/api/e2e-tests").json
        self.assertFalse(any(value["id"] == "website-" + run.id for value in history["items"]))
