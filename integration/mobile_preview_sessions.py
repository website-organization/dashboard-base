from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit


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

    def test_customer_opens_both_mobile_links_with_own_login(self):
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
        destinations = []

        def start(owner, destination, preview):
            destinations.append(urlsplit(destination()))
            return "d" * 32

        with patch("app.routes.mobile_viewer.start_browser", side_effect=start):
            for kind in ("original", "published"):
                viewer = "/portal/mobile/customer/" + kind
                self.assertIn(f'href="{viewer}"'.encode(), portal.data)
                self.assertEqual(client.get(viewer).status_code, 200)
                body = {"scope": "customer", "kind": kind, "tab": "e" * 32, "action": "open"}
                result = client.post("/portal/mobile/session", json=body, headers=headers)
                self.assertEqual(result.status_code, 200)
                self.assertTrue(result.json["stream"].startswith(viewer + "/frames/"))
        self.assertEqual(destinations[0].hostname, "example.org")
        self.assertEqual(destinations[1].netloc, urlsplit(self.origin).netloc)
        self.assertEqual(client.get("/portal/mobile/customer/working").status_code, 403)
