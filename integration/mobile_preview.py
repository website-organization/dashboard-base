import json
from threading import Condition
from unittest import TestCase
from urllib.parse import parse_qs, urlsplit

from app.database import database
from app.mobile_browser import MobileBrowser
from app.models import PreviewTicket
from app.preview_address import preview_hostname
from app.preview_handoff import issue_ticket
from app.working_preview_ticket import issue_working_ticket
from integration.mobile_preview_fixtures import ready_mobile_preview
from integration.mobile_preview_sessions import MobileSessionCases
from integration.support import IntegrationCase


class MobileFrameStreamCases(TestCase):
    def test_each_frame_arrives_with_complete_headers_for_the_next_part(self):
        browser = MobileBrowser.__new__(MobileBrowser)
        browser.closed = False
        browser.updated = Condition()
        browser.frame = b"first"
        stream = browser.stream()
        part = b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
        self.assertEqual(next(stream), part)
        self.assertEqual(next(stream), b"first\r\n" + part)
        browser.frame = b"second"
        self.assertEqual(next(stream), b"second\r\n" + part)
        stream.close()


class ActualMobilePreviewCases(MobileSessionCases, IntegrationCase):
    def setUp(self):
        super().setUp()
        self.application.config.update(
            SERVER_NAME="localhost:5000", PREFERRED_URL_SCHEME="http", WEBSITE_LOCAL_PREVIEW=True, DASHBOARD_RELEASE="local"
        )
        self.preview = ready_mobile_preview(self)
        self.customer = self.preview.customer
        self.browser = self.application.test_client()
        self.origin = "https://" + preview_hostname(self.customer.slug)
        self.headers = {"X-Website-Slug": self.customer.slug}

    def get(self, **parameters):
        return self.browser.get("/preview/enter", base_url=self.origin, query_string=parameters, headers=self.headers)

    def test_mobile_admin_entry_preserves_authentication_strips_ticket_and_can_reload(self):
        client = self.preview.admin_client
        launch = client.get(f"/api/admin/reviews/{self.customer.access_code}/open?destination=preview&mobile=1")
        self.assertEqual(launch.status_code, 303)
        parameters = parse_qs(urlsplit(launch.location).query)
        self.assertEqual(parameters["mobile"], ["published"])
        entry = self.browser.get(launch.location)
        self.assertEqual(entry.status_code, 303)
        self.assertEqual(entry.location, f"/portal/mobile/review-{self.customer.access_code}/published")
        origin = "http://localhost:5000"
        for _ in range(2):
            page = self.browser.get(entry.location, base_url=origin)
            self.assertEqual(page.status_code, 200)
            self.assertIn(b'id="phone-display"', page.data)
            self.assertNotIn(b"<iframe", page.data)
            self.assertNotIn(parameters["ticket"][0].encode(), page.data)
            self.assertEqual(page.headers["X-Frame-Options"], "DENY")
        self.assertEqual(self.browser.get(launch.location).status_code, 403)

    def test_legacy_handoff_can_be_used_once_and_is_scoped(self):
        token = issue_ticket(self.customer, self.preview.admin.id)
        response = self.get(ticket=token, mobile="1")
        self.assertEqual((response.status_code, response.location), (303, "/__preview/enter?mobile=1"))
        self.assertIn("HttpOnly", response.headers["Set-Cookie"])
        launch = self.get(mobile="1")
        viewer = self.browser.get(launch.location)
        self.assertEqual(viewer.status_code, 303)
        origin = "http://localhost:5000"
        self.assertEqual(self.browser.get(viewer.location, base_url=origin).status_code, 200)
        self.assertEqual(self.browser.get(viewer.location.replace("/published", "/working"), base_url=origin).status_code, 403)
        self.assertEqual(self.browser.get(launch.location).status_code, 403)
        self.assertEqual(database.session.query(PreviewTicket).count(), 0)
        self.assertEqual(self.get(ticket=token, mobile="1").status_code, 403)

    def test_mobile_wrapper_requires_existing_access_and_exact_https_preview_host(self):
        self.assertEqual(self.get(mobile="1").status_code, 401)
        self.assertEqual(self.browser.get("/portal/mobile/customer/original", base_url=self.origin).status_code, 403)
        for origin in [self.origin.replace("https://", "http://"), "https://unrelated.example.invalid"]:
            response = self.browser.get("/preview/enter?mobile=1", base_url=origin, headers=self.headers)
            self.assertEqual(response.status_code, 403)
        ticket = issue_ticket(self.customer, self.preview.admin.id)
        self.assertEqual(self.get(ticket=ticket, mobile="1").status_code, 303)
        self.preview.admin.role = "RETIRED_TEST"
        database.session.commit()
        self.assertEqual(self.get(mobile="1").status_code, 401)

    def test_mobile_working_preview_uses_its_own_ticket_and_session(self):
        record = {
            "slug": self.customer.slug,
            "sequence": 0,
            "commit": "c" * 40,
            "source_tree": "c" * 40,
            "source_sha256": "d" * 64,
            "build_id": self.preview.build.id,
            "round": 1,
        }
        directory = self.preview.root / self.customer.slug
        release = directory / "releases" / ("000000000000-" + record["commit"])
        release.mkdir()
        (release / "index.html").write_text("<p>Own working preview</p>")
        (directory / "working.json").write_text(json.dumps(record))
        token = issue_working_ticket(self.customer, self.preview.admin.id, 0)
        response = self.get(ticket=token, working="1", mobile="1")
        self.assertEqual((response.status_code, response.location), (303, "/__preview/enter?mobile=1"))
        self.assertIn("working_preview=", response.headers["Set-Cookie"])
        launch = self.get(mobile="1")
        entry = self.browser.get(launch.location)
        self.assertEqual(entry.status_code, 303)
        self.assertTrue(entry.location.endswith("/working"))
        portal = "http://localhost:5000"
        self.assertEqual(self.browser.get(entry.location, base_url=portal).status_code, 200)
        self.assertEqual(self.browser.get(entry.location.replace("/working", "/published"), base_url=portal).status_code, 403)
        authorized = self.browser.get("/api/website/authorize", base_url=self.origin, headers=self.headers)
        self.assertEqual(authorized.status_code, 204)
        self.assertEqual(authorized.headers["X-Website-Release"], "000000000000-" + "c" * 40)

    def test_admin_review_groups_mobile_and_desktop_buttons_and_preserves_mobile_handoff(self):
        route = f"/portal/review/{self.customer.access_code}"
        page = self.preview.admin_client.get(route)
        self.assertEqual(page.status_code, 200)
        self.assertIn((route + "/preview?mobile=1").encode(), page.data)
        self.assertIn(f"/portal/mobile/review-{self.customer.access_code}/original".encode(), page.data)
        mobile, desktop = page.data.split(b"<h3>Desktop</h3>")
        mobile = mobile.split(b"<h3>Mobil</h3>")[1]
        desktop = desktop.split(b"</section>", 1)[0]
        for group in (mobile, desktop):
            self.assertEqual(group.count(b'<button type="button" data-preview-url='), 2)
            self.assertIn("Original öffnen</button>".encode(), group)
            self.assertIn("Vorschau öffnen</button>".encode(), group)
        self.assertIn(f'data-preview-url="{route}/preview"'.encode(), desktop)
        self.assertNotIn(b"/mobile/", desktop)
        launch = self.preview.admin_client.get(route + "/preview?mobile=1")
        self.assertEqual(launch.status_code, 303)
        self.assertEqual(launch.location, f"/portal/mobile/review-{self.customer.access_code}/published")
        token = issue_ticket(self.customer)
        normal = self.get(ticket=token)
        self.assertEqual((normal.status_code, normal.location), (303, "/"))
