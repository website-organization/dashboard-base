from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from app.database import database
from app.live_access import live_identity
from app.models import PortalLoginLimit
from integration.reviewer_fixtures import ReviewerAccessCase


class ActualReviewerAccessCases(ReviewerAccessCase):
    def test_reviewer_page_receives_events_and_password_rotation_revokes_stream_access(self):
        self.assertEqual(self.login(self.password).status_code, 303)
        response = self.browser.get(self.route)
        self.assertIn(b"/static/order/order.js", response.data)
        self.assertIn("connect-src 'self'", response.headers["Content-Security-Policy"])
        headers = {"cookie": "session=" + self.browser.get_cookie("session").value}
        self.assertEqual(live_identity(self.application, headers), "admin")
        changed = self.client.post("/api/admin/preview-password", json={"confirmed": True, "version": 1}, headers=self.headers)
        self.assertEqual(changed.status_code, 200)
        self.assertIsNone(live_identity(self.application, headers))

    def test_actual_failed_reviewer_login_is_limited_and_exact_fifteen_minutes_reopens_window(self):
        for attempt in range(10):
            with self.subTest(attempt=attempt + 1):
                self.assertEqual(self.login("wrong-password").status_code, 401)
        limit = database.session.query(PortalLoginLimit).one()
        self.assertEqual(limit.attempts, 10)
        self.assertEqual(len(limit.key), 64)
        self.assertNotIn("127.0.0.1", limit.key)
        self.assertEqual(self.login(self.password).status_code, 429)
        base = datetime.now(UTC)
        limit.window_started_at = base
        database.session.commit()
        for difference, status in [(-1, 429), (0, 303)]:
            with self.subTest(microseconds=difference), patch("app.portal_review_access.datetime", wraps=datetime) as clock:
                clock.now.return_value = base + timedelta(minutes=15, microseconds=difference)
                self.assertEqual(self.login(self.password).status_code, status)
        self.assertEqual(limit.attempts, 0)
        with self.browser.session_transaction() as session:
            self.assertEqual(session["portal_reviewer_id"], self.admin.id)
            self.assertEqual(session["portal_reviewer_version"], 1)

    def test_actual_reviewer_login_csrf_origin_and_protected_actions_fail_before_rate_mutation(self):
        for supplied in [None, "", "wrong"]:
            data = {"password": self.password}
            if supplied is not None:
                data["csrf_token"] = supplied
            with self.subTest(csrf=supplied):
                self.assertEqual(self.browser.post(self.route + "/login", data=data).status_code, 403)
        self.assertEqual(
            self.browser.post(
                self.route + "/login", data={"password": self.password, "csrf_token": self.csrf()}, headers={"Origin": "https://other.invalid"}
            ).status_code,
            403,
        )
        self.assertEqual(database.session.query(PortalLoginLimit).count(), 0)
        self.assertEqual(self.browser.get(self.route + "/preview").status_code, 401)
        self.assertEqual(self.browser.post(self.route + "/changes", data={}).status_code, 401)
        response = self.browser.get(self.route)
        self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
        self.assertEqual(response.headers["X-Robots-Tag"], "noindex, nofollow")

    def test_actual_password_rotation_invalidates_existing_reviewer_session_and_old_password(self):
        self.assertEqual(self.login(self.password).status_code, 303)
        self.assertEqual(self.browser.get(self.route).status_code, 200)
        changed = self.client.post("/api/admin/preview-password", json={"confirmed": True, "version": 1}, headers=self.headers)
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(self.browser.get(self.route + "/preview").status_code, 401)
        with self.browser.session_transaction() as session:
            self.assertNotIn("portal_reviewer_id", session)
        self.assertEqual(self.login(self.password).status_code, 401)
        self.assertEqual(self.login(changed.json["password"]).status_code, 303)
        self.admin.role = "RETIRED_TEST"
        database.session.commit()
        self.assertEqual(self.browser.get(self.route + "/preview").status_code, 401)
