from app.database import database
from app.models import Job
from integration.fixtures import actors, approved_customer, customer_upload
from integration.support import IntegrationCase


class ActualAccessCases(IntegrationCase):
    def test_actual_admin_and_freelancer_route_roles(self):
        self.assertEqual(self.client.get("/api/tests").status_code, 401)
        admin, freelancer = actors()
        response = self.client.post("/api/login", json={"username": admin.username, "password": "Own-Integration-Password!"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["role"], "ADMIN")
        self.assertGreater(len(self.client.get("/api/tests").json["unit_tests"]), 10)
        response = self.client.post(
            "/api/login",
            json={"username": freelancer.username, "password": "Own-Freelancer-Password!"},
            headers={"X-CSRF-Token": response.json["csrf_token"]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/session").json["role"], "FREELANCER")
        self.assertEqual(self.client.get("/api/tests").status_code, 403)
        self.assertEqual(self.client.get("/api/billing-settings").status_code, 403)
        self.assertEqual(self.client.get("/api/freelancers").status_code, 403)

    def test_actual_mutation_denied_before_job_creation(self):
        admin, _ = actors()
        login = self.client.post("/api/login", json={"username": admin.username, "password": "Own-Integration-Password!"})
        self.assertEqual(login.status_code, 200)
        body = {"suite": "unit", "request_key": "a" * 32, "test_ids": ["tax-exclusive"], "confirmed": True}
        for token in [None, "", "wrong", "é"]:
            with self.subTest(token=token):
                response = self.client.post("/api/tests/runs", json=body, headers={"X-CSRF-Token": token} if token is not None else {})
                self.assertEqual(response.status_code, 403)
                self.assertEqual(database.session.query(Job).count(), 0)
        token = login.json["csrf_token"]
        response = self.client.post("/api/tests/runs", json=body, headers={"X-CSRF-Token": token})
        self.assertEqual(response.status_code, 202)
        self.assertEqual(database.session.query(Job).count(), 1)
        self.assertEqual(self.client.post("/api/tests/runs", json=body, headers={"X-CSRF-Token": token}).json["id"], response.json["id"])
        self.assertEqual(database.session.query(Job).count(), 1)

    def test_actual_customer_upload_cannot_cross_tenant_boundary(self):
        first, second = approved_customer(1), approved_customer(2)
        first_upload, second_upload = customer_upload(first), customer_upload(second, b"other-isolated-content")
        self.assertEqual(self.client.get("/portal/uploads/" + str(first_upload.id)).status_code, 401)
        self.assertEqual(self.client.get("/portal/login").status_code, 200)
        with self.client.session_transaction() as session:
            csrf = session["portal_csrf"]
        response = self.client.post("/portal/login", data={"customer_code": first.access_code, "csrf_token": csrf})
        self.assertEqual(response.status_code, 303)
        response = self.client.get("/portal/uploads/" + str(first_upload.id))
        self.assertEqual((response.status_code, response.data), (200, b"own-isolated-content"))
        self.assertEqual(self.client.get("/portal/uploads/" + str(second_upload.id)).status_code, 404)
        first_upload.sha256 = "0" * 64
        database.session.commit()
        self.assertEqual(self.client.get("/portal/uploads/" + str(first_upload.id)).status_code, 503)
