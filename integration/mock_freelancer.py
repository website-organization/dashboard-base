import hashlib
import secrets

from sqlalchemy import select

from app.database import database
from app.e2e_scenarios import scenario_unavailable
from app.mock_freelancer import remove_mock_freelancer
from app.mock_run_state import begin_mock_run
from app.mock_setup import mock_catalog
from app.models import AuditLog, LeadAssignment, Target, User
from app.security import decrypt_password
from integration.mock_freelancer_fixtures import MockFreelancerCase


class MockFreelancerCleanupCases(MockFreelancerCase):
    def test_real_reset_removes_mock_account_invalidates_session_and_preserves_audit_and_reports(self):
        site = self.sites()[0]
        user = database.session.get(User, site.freelancer_id)
        identifier, username, password = user.id, user.username, decrypt_password(user)
        client = self.application.test_client()
        login = client.post("/api/login", json={"username": username, "password": password})
        self.assertEqual(login.status_code, 200)
        headers = {"X-CSRF-Token": login.json["csrf_token"]}
        for status in ["NOT_SUITABLE", "NOT_CALLED"]:
            self.assertEqual(client.post(f"/api/leads/{site.target_id}/status", json={"status": status}, headers=headers).status_code, 200)
        logs = {row.id: (row.action, row.entity) for row in database.session.scalars(select(AuditLog).where(AuditLog.actor_id == identifier))}
        self.assertTrue(logs)
        run = self.clean_standard_run()
        self.assertIsNone(database.session.get(User, identifier))
        self.assertTrue(all(value.freelancer_id is None for value in self.sites()))
        self.assertEqual(client.get("/api/leads").status_code, 401)
        fresh_client = self.application.test_client()
        self.assertEqual(fresh_client.post("/api/login", json={"username": username, "password": password}).status_code, 401)
        for key, expected in logs.items():
            row = database.session.get(AuditLog, key)
            self.assertEqual((row.action, row.entity), expected)
            self.assertIsNone(row.actor_id)
        self.assertEqual(run.report["freelancer_cleanup"], {"removed": True, "user_id": identifier})
        history = self.admin_client.get("/api/mock-websites/runs")
        self.assertEqual(history.status_code, 200)
        self.assertTrue(any(value["id"] == run.id for value in history.json["runs"]))
        listed = self.admin_client.get("/api/freelancers")
        self.assertEqual(listed.status_code, 200)
        self.assertNotIn(identifier, [value["id"] for value in listed.json])

    def test_next_start_recreates_only_own_account_and_preserves_original_targets_and_dns_tokens(self):
        original = {site.slug: (site.target_id, hashlib.sha256(site.verification_token.encode()).hexdigest()) for site in self.sites()}
        identifier = self.sites()[0].freelancer_id
        self.clean_standard_run()
        self.assertIsNone(scenario_unavailable("website-flow"))
        self.assertFalse(mock_catalog()["configured"])
        next_run = begin_mock_run(self.admin.id, secrets.token_hex(16))
        current = self.sites()
        self.assertNotEqual(current[0].freelancer_id, identifier)
        self.assertEqual(len({site.freelancer_id for site in current}), 1)
        self.assertEqual({site.slug: (site.target_id, hashlib.sha256(site.verification_token.encode()).hexdigest()) for site in current}, original)
        self.assertEqual(begin_mock_run(self.admin.id, next_run.request_key).id, next_run.id)
        self.assertIsNotNone(database.session.get(User, self.freelancer.id))
        self.assertTrue(mock_catalog()["configured"])

    def test_unassigned_mock_targets_cannot_be_reserved_by_a_real_freelancer(self):
        self.clean_standard_run()
        target = Target(url="https://own-reservation.example.invalid", contact_person="Own normal lead", email="own@example.invalid", phone_number="")
        database.session.add(target)
        database.session.commit()
        csrf = self.freelancer_client.get("/api/session").json["csrf_token"]
        response = self.freelancer_client.post("/api/leads/reserve", json={}, headers={"X-CSRF-Token": csrf})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["reserved"], 1)
        identifiers = set(database.session.scalars(select(LeadAssignment.target_id).where(LeadAssignment.freelancer_id == self.freelancer.id)))
        self.assertEqual(identifiers, {target.id})
        self.assertTrue(all(site.freelancer_id is None for site in self.sites()))

    def test_active_or_incompletely_reset_run_keeps_its_mock_account(self):
        sites = self.sites()
        identifier = sites[0].freelancer_id
        run = begin_mock_run(self.admin.id, secrets.token_hex(16))
        for run_id in [None, run.id]:
            with self.subTest(run_id=run_id), self.assertRaises(ValueError):
                remove_mock_freelancer(sites, self.admin.id, run_id)
            database.session.rollback()
            self.assertIsNotNone(database.session.get(User, identifier))

    def test_foreign_assignment_or_audit_reference_prevents_account_removal_without_partial_changes(self):
        sites = self.sites()
        identifier = sites[0].freelancer_id
        foreign = Target(
            url="https://foreign-own-fixture.invalid", contact_person="Unrelated fixture", email="other@example.invalid", phone_number=""
        )
        database.session.add(foreign)
        database.session.flush()
        assignment = LeadAssignment(target_id=foreign.id, freelancer_id=identifier)
        database.session.add(assignment)
        database.session.commit()
        with self.assertRaises(ValueError):
            remove_mock_freelancer(sites, self.admin.id)
        database.session.rollback()
        self.assertIsNotNone(database.session.get(User, identifier))
        self.assertEqual(database.session.get(LeadAssignment, assignment.id).target_id, foreign.id)
        database.session.delete(assignment)
        log = AuditLog(actor_id=identifier, action="OWN_FOREIGN_AUDIT_REFERENCE", entity="foreign-record")
        database.session.add(log)
        database.session.commit()
        with self.assertRaises(ValueError):
            remove_mock_freelancer(sites, self.admin.id)
        database.session.rollback()
        self.assertEqual(database.session.get(AuditLog, log.id).actor_id, identifier)
        self.assertTrue(all(site.freelancer_id == identifier for site in self.sites()))
