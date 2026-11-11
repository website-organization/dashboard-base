from integration.fixtures import actors, approved_customer
from integration.support import IntegrationCase


class ReviewerAccessCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.admin, self.freelancer = actors()
        self.customer = approved_customer(1)
        login = self.client.post("/api/login", json={"username": self.admin.username, "password": "Own-Integration-Password!"})
        self.headers = {"X-CSRF-Token": login.json["csrf_token"]}
        generated = self.client.post("/api/admin/preview-password", json={"confirmed": True, "version": 0}, headers=self.headers)
        self.assertEqual(generated.status_code, 200)
        self.password = generated.json["password"]
        self.browser = self.application.test_client()
        self.route = "/portal/review/" + self.customer.access_code
        self.assertEqual(self.browser.get(self.route).status_code, 200)

    def csrf(self):
        with self.browser.session_transaction() as session:
            return session["portal_csrf"]

    def login(self, password):
        return self.browser.post(self.route + "/login", data={"password": password, "csrf_token": self.csrf()})
