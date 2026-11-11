from datetime import UTC, datetime

from app.database import database
from app.models import CustomerOrder
from integration.fixtures import actors, approved_customer
from integration.support import IntegrationCase


class InventoryCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.admin, self.freelancer = actors()
        self.admin_client = self.application.test_client()
        response = self.admin_client.post("/api/login", json={"username": self.admin.username, "password": "Own-Integration-Password!"})
        self.assertEqual(response.status_code, 200)
        self.headers = {"X-CSRF-Token": response.json["csrf_token"]}
        self.freelancer_client = self.application.test_client()
        response = self.freelancer_client.post("/api/login", json={"username": self.freelancer.username, "password": "Own-Freelancer-Password!"})
        self.assertEqual(response.status_code, 200)
        self.freelancer_headers = {"X-CSRF-Token": response.json["csrf_token"]}

    def customer(self, index, ordered=True):
        customer = approved_customer(index)
        if ordered:
            order = CustomerOrder(
                customer_id=customer.id,
                billing={"company_name": f"Own {index}"},
                terms_version="own-1",
                terms_text="Own integration terms",
                confirmed_at=datetime.now(UTC),
            )
            database.session.add(order)
            database.session.commit()
        return customer

    def get(self, path, **query):
        response = self.admin_client.get(path, query_string=query)
        self.assertEqual(response.status_code, 200, response.json)
        return response.json
