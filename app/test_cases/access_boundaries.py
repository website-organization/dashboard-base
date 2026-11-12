import json
import unittest

from flask import Blueprint, Flask, session
from werkzeug.exceptions import BadRequest, Forbidden, UnsupportedMediaType

from app.access import protect_request
from app.portal_access import portal_csrf, verify_portal_csrf
from app.requests import json_body


class AccessBoundaryCases(unittest.TestCase):
    def setUp(self):
        self.application = Flask(__name__)
        self.application.secret_key = "only-isolated-unit-context"
        portal = Blueprint("customer_pages", __name__)
        portal.add_url_rule("/order", "order", lambda: "own", methods=["POST"])
        self.application.register_blueprint(portal)
        review = Blueprint("portal_review", __name__)
        review.add_url_rule("/review", "review", lambda: "own", methods=["POST"])
        self.application.register_blueprint(review)

    def test_safe_methods_and_anonymous_login(self):
        for method in ["GET", "HEAD", "OPTIONS"]:
            with (
                self.subTest(method=method),
                self.application.test_request_context("/", method=method, headers={"Origin": "https://foreign.invalid"}),
            ):
                self.assertIsNone(protect_request())
        with self.application.test_request_context("/", method="POST"):
            self.assertIsNone(protect_request())

    def test_origin_requires_exact_scheme_host_and_port(self):
        for origin in ["http://localhost", "http://localhost/"]:
            with self.subTest(origin=origin), self.application.test_request_context("/", method="POST", headers={"Origin": origin}):
                self.assertIsNone(protect_request())
        for origin in ["https://localhost", "http://localhost:444", "http://localhost.evil.invalid", "null", "https://foreign.invalid"]:
            with (
                self.subTest(origin=origin),
                self.application.test_request_context("/", method="POST", headers={"Origin": origin}),
                self.assertRaises(Forbidden),
            ):
                protect_request()

    def test_authenticated_csrf_invalid_and_non_ascii(self):
        for supplied in [None, "", "wrong", "é", "a" * 63, "a" * 65]:
            with (
                self.subTest(supplied=supplied),
                self.application.test_request_context("/", method="POST", headers={"X-CSRF-Token": supplied} if supplied is not None else {}),
            ):
                session.update(user_id=1, csrf_token="a" * 64)
                with self.assertRaises(Forbidden):
                    protect_request()
        with self.application.test_request_context("/", method="POST", headers={"X-CSRF-Token": "a" * 64}):
            session.update(user_id=1, csrf_token="a" * 64)
            self.assertIsNone(protect_request())

    def test_authenticated_session_requires_nonempty_csrf(self):
        for expected in [None, "", 123, "é"]:
            with self.subTest(expected=expected), self.application.test_request_context("/", method="POST"):
                session.update(user_id=1, csrf_token=expected)
                with self.assertRaises(Forbidden):
                    protect_request()

    def test_customer_form_has_own_csrf_and_still_checks_origin(self):
        for path in ["/order", "/review"]:
            with self.subTest(path=path):
                with self.application.test_request_context(path, method="POST"):
                    session.update(user_id=1)
                    self.assertIsNone(protect_request())
                with self.application.test_request_context(path, method="POST", headers={"Origin": "https://foreign.invalid"}):
                    session.update(user_id=1)
                    with self.assertRaises(Forbidden):
                        protect_request()

    def test_portal_token_stable_in_session_and_header_or_form(self):
        with self.application.test_request_context("/"):
            token = portal_csrf()
            self.assertEqual(portal_csrf(), token)
            self.assertGreaterEqual(len(token), 32)
        for headers, data in [({"X-CSRF-Token": "own-token"}, {}), ({}, {"csrf_token": "own-token"})]:
            with self.subTest(headers=headers, data=data), self.application.test_request_context("/", method="POST", headers=headers, data=data):
                session["portal_csrf"] = "own-token"
                self.assertIsNone(verify_portal_csrf())
        for supplied in ["", "wrong", "é"]:
            with self.subTest(supplied=supplied), self.application.test_request_context("/", method="POST", headers={"X-CSRF-Token": supplied}):
                session["portal_csrf"] = "own-token"
                with self.assertRaises(Forbidden):
                    verify_portal_csrf()
        for expected in [None, ""]:
            with self.subTest(expected=expected), self.application.test_request_context("/", method="POST", headers={"X-CSRF-Token": "own-token"}):
                session["portal_csrf"] = expected
                with self.assertRaises(Forbidden):
                    verify_portal_csrf()

    def test_json_body_container_and_unknown_fields(self):
        for body in [None, [], "text", 1, {"unexpected": True}]:
            with (
                self.subTest(body=body),
                self.application.test_request_context("/", method="POST", data=json.dumps(body), content_type="application/json"),
                self.assertRaises(BadRequest),
            ):
                json_body({"allowed"})
        for body in [{}, {"allowed": "own"}]:
            with self.subTest(body=body), self.application.test_request_context("/", method="POST", json=body):
                self.assertEqual(json_body({"allowed"}), body)
        with (
            self.application.test_request_context("/", method="POST", data="not-json", content_type="application/json"),
            self.assertRaises(BadRequest),
        ):
            json_body({"allowed"})
        with self.application.test_request_context("/", method="POST", data="text"), self.assertRaises(UnsupportedMediaType):
            json_body({"allowed"})
