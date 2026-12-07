from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from app.demo_access import preview_session


class MobileSessionCases:
    def test_session_requires_csrf_and_uses_same_owner_on_reconnect(self):
        client = self.preview.admin_client
        scope = "review-" + self.customer.access_code
        self.assertEqual(client.get("/portal/mobile/" + scope + "/published").status_code, 200)
        with client.session_transaction() as state:
            headers = {"X-CSRF-Token": state["portal_csrf"]}
        body = {"scope": scope, "kind": "published", "tab": "a" * 32, "action": "open"}
        endpoint = "/portal/mobile/session"
        self.assertEqual(client.post(endpoint, json=body).status_code, 403)
        owners = []
        destinations = []

        def start(owner, destination, preview):
            owners.append(owner)
            destinations.append(urlsplit(destination()))
            return "d" * 32

        with patch("app.routes.mobile_viewer.start_browser", side_effect=start):
            first = client.post(endpoint, json=body, headers=headers)
            self.assertEqual(first.status_code, 200)
            self.assertTrue(first.json["stream"].endswith("/" + "d" * 32))
            self.assertEqual(client.post(endpoint, json=body, headers=headers).json, first.json)
            self.assertEqual(owners[0], owners[1])
            self.assertEqual(destinations[0].netloc, urlsplit(self.origin).netloc)
            self.assertEqual(set(parse_qs(destinations[0].query)), {"ticket"})
            self.assertEqual(client.post(endpoint, json={**body, "tab": "b" * 32}, headers=headers).status_code, 200)
            self.assertNotEqual(owners[0], owners[-1])
            self.assertEqual(client.get(first.json["stream"]).status_code, 410)
            body.update(kind="working", scope="customer")
            self.assertEqual(client.post(endpoint, json=body, headers=headers).status_code, 403)

    def test_customer_keeps_regular_preview_and_cannot_access_admin_emulation(self):
        client = self.browser
        self.assertEqual(client.get("/portal/login").status_code, 200)
        with client.session_transaction() as state:
            csrf = state["portal_csrf"]
        login = client.post("/portal/login", data={"customer_code": self.customer.access_code, "csrf_token": csrf})
        self.assertEqual(login.status_code, 303)
        portal = client.get(login.location)
        self.assertEqual(portal.status_code, 200)
        with client.session_transaction() as state:
            headers = {"X-CSRF-Token": state["portal_csrf"]}
        self.assertNotIn(b"/portal/mobile/", portal.data)
        self.assertIn(b'href="/portal/preview"', portal.data)
        launch = client.get("/portal/preview")
        self.assertEqual(launch.status_code, 303)
        normal = self.get(ticket=parse_qs(urlsplit(launch.location).query)["ticket"][0])
        self.assertEqual((normal.status_code, normal.location), (303, "/"))
        self.assertEqual(self.get(mobile="1").status_code, 403)
        with client.session_transaction() as state:
            state["mobile_grants"] = {"old": {"customer": self.customer.id, "kind": "published", "cookie": preview_session(self.customer)}}
        for scope in ("customer", "grant-old", "review-" + self.customer.access_code):
            for kind in ("original", "published", "working"):
                viewer = f"/portal/mobile/{scope}/{kind}"
                status = 401 if scope.startswith("review-") else 403
                self.assertEqual(client.get(viewer).status_code, status)
                body = {"scope": scope, "kind": kind, "tab": "e" * 32, "action": "open"}
                self.assertEqual(client.post("/portal/mobile/session", json=body, headers=headers).status_code, status)
                self.assertEqual(client.get(viewer + "/frames/" + body["tab"] + "/" + "f" * 32).status_code, status)
