from unittest.mock import patch

from app.admin_preview_settings import password_reviewer, preview_settings_details
from app.database import database
from app.demo_access import preview_session, valid_preview_session
from app.models import AdminPreviewSettings, AuditLog
from integration.fixtures import actors, approved_customer
from integration.support import IntegrationCase


class ActualPreviewPasswordCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.admin, self.freelancer = actors()
        response = self.client.post("/api/login", json={"username": self.admin.username, "password": "Own-Integration-Password!"})
        self.headers = {"X-CSRF-Token": response.json["csrf_token"]}
        self.route = "/api/admin/preview-password"

    def generate(self, version):
        return self.client.post(self.route, json={"confirmed": True, "version": version}, headers=self.headers)

    def test_actual_password_generation_encrypts_version_and_rejects_stale_mutation(self):
        self.assertEqual(preview_settings_details()["version"], 0)
        first = self.generate(0)
        self.assertEqual(first.status_code, 200)
        self.assertEqual((first.json["version"], len(first.json["password"])), (1, 12))
        stored = database.session.get(AdminPreviewSettings, 1)
        self.assertNotIn(first.json["password"].encode(), stored.ciphertext)
        self.assertEqual(password_reviewer(first.json["password"]), self.admin)
        self.assertEqual(self.generate(0).status_code, 409)
        self.assertEqual(preview_settings_details()["password"], first.json["password"])
        second = self.generate(1)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json["version"], 2)
        self.assertNotEqual(second.json["password"], first.json["password"])
        self.assertIsNone(password_reviewer(first.json["password"]))
        self.assertEqual(password_reviewer(second.json["password"]), self.admin)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="ADMIN_PREVIEW_PASSWORD_GENERATED").count(), 2)

    def test_actual_password_api_requires_admin_csrf_confirmation_and_integer_version(self):
        for body in [{}, {"confirmed": 1, "version": 0}, {"confirmed": True, "version": True}, {"confirmed": True, "version": -1}]:
            with self.subTest(body=body):
                self.assertEqual(self.client.post(self.route, json=body, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.post(self.route, json={"confirmed": True, "version": 0}).status_code, 403)
        anonymous = self.application.test_client()
        self.assertEqual(anonymous.get(self.route).status_code, 401)
        login = anonymous.post("/api/login", json={"username": self.freelancer.username, "password": "Own-Freelancer-Password!"})
        self.assertEqual(anonymous.get(self.route).status_code, 403)
        self.assertEqual(
            anonymous.post(self.route, json={"confirmed": True, "version": 0}, headers={"X-CSRF-Token": login.json["csrf_token"]}).status_code, 403
        )
        self.assertIsNone(database.session.get(AdminPreviewSettings, 1))
        self.assertEqual(database.session.query(AuditLog).count(), 0)

    def test_actual_reviewer_token_expires_in_one_hour_and_tracks_role_and_password_version(self):
        customer = approved_customer(1)
        self.assertEqual(self.generate(0).status_code, 200)
        with patch("itsdangerous.timed.time.time", return_value=1_000_000_000):
            token = preview_session(customer, self.admin.id)
        for seconds, allowed in [(3599, True), (3600, True), (3601, False)]:
            with self.subTest(seconds=seconds), patch("itsdangerous.timed.time.time", return_value=1_000_000_000 + seconds):
                self.assertEqual(valid_preview_session(customer, token), allowed)
        token = preview_session(customer, self.admin.id)
        self.assertEqual(self.generate(1).status_code, 200)
        self.assertFalse(valid_preview_session(customer, token))
        token = preview_session(customer, self.admin.id)
        self.admin.role = "RETIRED_TEST"
        database.session.commit()
        self.assertFalse(valid_preview_session(customer, token))
        self.assertIsNone(password_reviewer(preview_settings_details()["password"]))
