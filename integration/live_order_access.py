import asyncio

from app.database import database
from app.live_access import live_identity
from app.live_server import LiveApplication
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class LiveOrderAccessTests(IntegrationCase):
    def headers(self):
        return {"cookie": "session=" + self.client.get_cookie("session").value}

    def test_customer_order_page_binds_only_its_own_stream_without_portal_login(self):
        customer, other = approved_customer(1), approved_customer(2)
        response = self.client.get("/customer/" + customer.access_code)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"/static/order/order.js", response.data)
        self.assertIn("connect-src 'self'", response.headers["Content-Security-Policy"])
        self.assertEqual(live_identity(self.application, self.headers(), customer.id), "customer:" + customer.id)
        self.assertIsNone(live_identity(self.application, self.headers(), other.id))
        self.assertIsNone(live_identity(self.application, self.headers()))
        with self.client.session_transaction() as session:
            self.assertNotIn("portal_customer", session)

    def test_two_customer_tabs_keep_separate_scope_and_code_rotation_revokes_only_its_owner(self):
        customer, other = approved_customer(1), approved_customer(2)
        for current in (customer, other):
            self.assertEqual(self.client.get("/customer/" + current.access_code).status_code, 200)
        for current in (customer, other):
            self.assertEqual(live_identity(self.application, self.headers(), current.id), "customer:" + current.id)
        customer.access_code = "Rotated123"
        database.session.commit()
        self.assertIsNone(live_identity(self.application, self.headers(), customer.id))
        self.assertEqual(live_identity(self.application, self.headers(), other.id), "customer:" + other.id)

    def test_stream_rejects_malformed_and_unbound_customer_parameters(self):
        async def exercise():
            server = LiveApplication(self.application)
            for query, expected in (
                (b"customer=%00", 400),
                (b"customer=123456789", 400),
                (b"customer=", 400),
                (b"customer=a&customer=b", 400),
                (b"other=value", 400),
                (b"customer=unknown", 401),
            ):
                messages = []

                async def send(message, messages=messages):
                    messages.append(message)

                async def receive():
                    return {"type": "http.disconnect"}

                await server({"type": "http", "method": "GET", "path": "/api/live", "query_string": query, "headers": []}, receive, send)
                self.assertEqual(messages[0]["status"], expected)

        asyncio.run(exercise())
