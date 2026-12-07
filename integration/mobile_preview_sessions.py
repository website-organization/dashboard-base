from secrets import token_hex
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from app.demo_access import preview_session
from app.mobile_browser import sessions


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

        def start(owner, destination, preview, grant, generation):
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

    def test_eight_viewers_reconnect_at_capacity_and_release_stream_and_session_slots(self):
        client = self.preview.admin_client
        scope = "review-" + self.customer.access_code
        client.get(f"/portal/mobile/{scope}/original")
        with client.session_transaction() as state:
            headers = {"X-CSRF-Token": state["portal_csrf"]}

        def request(action, tab, generation=None):
            body = {"action": action, "tab": f"{tab:032x}", "scope": scope, "kind": "original", "generation": generation}
            return client.post("/portal/mobile/session", json=body, headers=headers)

        def create_browser(*_):
            browser = Mock(closed=False, generation=token_hex(16))
            browser.stream.side_effect = lambda: iter([b"frame"])
            browser.close.side_effect = lambda: setattr(browser, "closed", True)
            return browser

        with patch.dict(sessions, clear=True), patch("app.mobile_browser.MobileBrowser", side_effect=create_browser):
            opened = [request("open", tab) for tab in range(8)]
            self.assertEqual([item.status_code for item in opened], [200] * 8)
            self.assertEqual(request("open", 8).status_code, 429)
            self.assertEqual(request("open", 0).json, opened[0].json)
            previous = opened[0].json["generation"]
            opened[0] = request("open", 0, token_hex(16))
            self.assertNotEqual(opened[0].json["generation"], previous)
            self.assertEqual(request("release", 0, previous).status_code, 410)
            self.assertEqual(request("heartbeat", 0, opened[0].json["generation"]).status_code, 200)
            upgrade = {"Connection": "Upgrade", "Upgrade": "websocket", "Origin": "https://unrelated.example.invalid"}
            self.assertEqual(client.get(opened[0].json["stream"], headers=upgrade).status_code, 403)
            streams = [client.get(item.json["stream"]) for item in opened]
            try:
                self.assertEqual([item.status_code for item in streams], [200] * 8)
                self.assertEqual(client.get(opened[0].json["stream"]).status_code, 429)
                self.assertEqual(client.get("/api/health").status_code, 200)
                streams[0].close()
                self.assertEqual(request("release", 0, opened[0].json["generation"]).status_code, 200)
                replacement = request("open", 8)
                self.assertEqual(replacement.status_code, 200)
                with client.get(replacement.json["stream"]) as response:
                    self.assertEqual(response.status_code, 200)
            finally:
                for stream in streams[1:]:
                    stream.close()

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
                frames = viewer + "/frames/" + body["tab"] + "/" + "f" * 32
                self.assertEqual(client.get(frames).status_code, status)
                upgrade = {"Connection": "Upgrade", "Upgrade": "websocket", "Origin": "http://localhost:5000"}
                self.assertEqual(client.get(frames, headers=upgrade).status_code, status)
