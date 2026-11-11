from app.database import database
from app.models import AuditLog, User
from integration.fixtures import actors
from integration.support import IntegrationCase


class ActualAuthenticationCases(IntegrationCase):
    def test_actual_disabled_initial_setup_never_creates_administrator(self):
        response = self.client.post("/api/login", json={"username": "own-first-admin", "password": "Own-Integration-Password!"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(database.session.query(User).count(), 0)
        self.assertEqual(database.session.query(AuditLog).count(), 0)
        self.assertEqual(self.client.get("/api/session").status_code, 401)

    def test_actual_login_validates_container_field_types_and_exact_lengths_without_session(self):
        actors()
        for body in [
            [],
            None,
            "wrong",
            {},
            {"username": "own", "password": "x" * 10, "role": "ADMIN"},
            {"username": None, "password": "x" * 10},
            {"username": 7, "password": "x" * 10},
            {"username": "own", "password": True},
            {"username": "own", "password": []},
        ]:
            with self.subTest(body=body):
                response = self.client.post("/api/login", data="null", content_type="application/json") if body is None else None
                response = response or self.client.post("/api/login", json=body)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.client.get("/api/session").status_code, 401)
        for username_length, password_length, status in [(0, 10, 400), (1, 9, 400), (1, 10, 401), (80, 256, 401), (81, 256, 400), (80, 257, 400)]:
            with self.subTest(username=username_length, password=password_length):
                response = self.client.post("/api/login", json={"username": "u" * username_length, "password": "p" * password_length})
                self.assertEqual(response.status_code, status)
                self.assertEqual(self.client.get("/api/session").status_code, 401)
        self.assertEqual(database.session.query(User).count(), 2)
        self.assertEqual(database.session.query(AuditLog).count(), 0)

    def test_actual_login_logout_rotates_csrf_and_preserves_credentials_without_leaking_passwords(self):
        admin, freelancer = actors()
        original = (admin.password_hash, freelancer.password_ciphertext, freelancer.password_nonce, freelancer.password_tag)
        for user, password in [(admin, "Own-Integration-Password!"), (freelancer, "Own-Freelancer-Password!")]:
            with self.subTest(role=user.role):
                self.assertEqual(self.client.post("/api/login", json={"username": user.username, "password": "Wrong-Password!"}).status_code, 401)
                first = self.client.post("/api/login", json={"username": user.username, "password": password})
                self.assertEqual(first.status_code, 200)
                self.assertEqual(set(first.json), {"id", "username", "role", "csrf_token"})
                self.assertEqual((first.json["id"], first.json["role"]), (user.id, user.role))
                self.assertEqual(self.client.post("/api/logout").status_code, 403)
                self.assertEqual(self.client.post("/api/logout", headers={"X-CSRF-Token": first.json["csrf_token"]}).status_code, 204)
                self.assertEqual(self.client.get("/api/session").status_code, 401)
                second = self.client.post("/api/login", json={"username": user.username, "password": password})
                self.assertNotEqual(first.json["csrf_token"], second.json["csrf_token"])
                self.assertEqual(self.client.post("/api/logout", headers={"X-CSRF-Token": first.json["csrf_token"]}).status_code, 403)
                self.assertEqual(self.client.post("/api/logout", headers={"X-CSRF-Token": second.json["csrf_token"]}).status_code, 204)
        self.assertEqual((admin.password_hash, freelancer.password_ciphertext, freelancer.password_nonce, freelancer.password_tag), original)
