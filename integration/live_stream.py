import asyncio
import json

from app.database import database
from app.live_access import live_identity
from app.live_server import LiveApplication
from app.models import User
from integration.fixtures import approved_customer
from integration.support import IntegrationCase
from migrations.live_events_sql import install_notifications


class LiveStreamTests(IntegrationCase):
    def setUp(self):
        super().setUp()
        with database.engine.begin() as connection:
            install_notifications(connection)
        self.admin = User(username="admin", role="ADMIN")
        database.session.add(self.admin)
        database.session.commit()
        with self.client.session_transaction() as session:
            session["user_id"] = self.admin.id

    def headers(self):
        return {"cookie": "session=" + self.client.get_cookie("session").value}

    def test_identity_rejects_missing_forged_and_revoked_session(self):
        self.assertIsNone(live_identity(self.application, {}))
        self.assertIsNone(live_identity(self.application, {"cookie": "session=forged"}))
        self.assertEqual(live_identity(self.application, self.headers()), "admin")
        self.admin.role = "DISABLED"
        database.session.commit()
        self.assertIsNone(live_identity(self.application, self.headers()))

    def test_portal_identity_is_customer_scoped_and_revocation_is_observed(self):
        customer = approved_customer(1)
        self.client = self.application.test_client()
        self.client.get("/portal/login")
        with self.client.session_transaction() as session:
            csrf = session["portal_csrf"]
        response = self.client.post("/portal/login", data={"customer_code": customer.access_code, "csrf_token": csrf})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(live_identity(self.application, self.headers()), "customer:" + customer.id)
        customer.access_code = "changed123"
        database.session.commit()
        self.assertIsNone(live_identity(self.application, self.headers()))

    def test_stream_delivers_real_commit_and_releases_subscription_on_disconnect(self):
        async def exercise():
            server = LiveApplication(self.application)
            await server.hub.start()
            incoming = asyncio.Queue()
            messages = []
            try:

                async def send(message, messages=messages):
                    messages.append(message)
                    content = message.get("body", b"")
                    if b"event: change" not in content:
                        return
                    event = json.loads(content.decode().split("data: ", 1)[1].strip())
                    if event["tables"] == ["*"]:
                        self.admin.username = "admin-updated"
                        database.session.commit()
                    else:
                        self.assertEqual(event["tables"], ["users"])
                        await incoming.put({"type": "http.disconnect"})

                scope = {
                    "type": "http",
                    "method": "GET",
                    "path": "/api/live",
                    "headers": [(key.encode(), value.encode()) for key, value in self.headers().items()],
                }
                await asyncio.wait_for(server(scope, incoming.get, send), timeout=3)
                self.assertEqual(messages[0]["status"], 200)
                self.assertEqual(len([item for item in messages if b"event: change" in item.get("body", b"")]), 2)
                self.assertFalse(server.hub.listeners)
                self.assertIn((b"x-accel-buffering", b"no"), messages[0]["headers"])
            finally:
                await server.hub.stop()

        asyncio.run(exercise())

    def test_stream_rejects_unauthorized_cross_site_and_unavailable_listener(self):
        async def exercise():
            server = LiveApplication(self.application)
            for headers, expected in (({}, 401), ({"sec-fetch-site": "cross-site"}, 403), (self.headers(), 503)):
                messages = []

                async def send(message, messages=messages):
                    messages.append(message)

                async def receive():
                    return {"type": "http.disconnect"}

                await server(
                    {
                        "type": "http",
                        "method": "GET",
                        "path": "/api/live",
                        "headers": [(key.encode(), value.encode()) for key, value in headers.items()],
                    },
                    receive,
                    send,
                )
                self.assertEqual(messages[0]["status"], expected)
                self.assertFalse(server.hub.listeners)

        asyncio.run(exercise())
