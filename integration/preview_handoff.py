import hashlib
import json
from datetime import datetime, timedelta
from unittest.mock import patch

from werkzeug.exceptions import HTTPException

from app.database import database
from app.demo_access import preview_session, valid_preview_session
from app.models import PreviewTicket, Target
from app.preview_address import preview_hostname
from app.preview_handoff import consume_ticket, issue_ticket, ticket_serializer
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualPreviewHandoffCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.preview = ready_preview(self)
        self.customer = self.preview.customer

    def reject(self, token, slug=None):
        with self.assertRaises(HTTPException) as failure:
            consume_ticket(slug or self.customer.slug, token)
        self.assertEqual(failure.exception.code, 403)

    def test_actual_customer_ticket_is_hashed_in_database_and_consumed_exactly_once(self):
        token = issue_ticket(self.customer)
        value = ticket_serializer().loads(token)
        row = database.session.query(PreviewTicket).one()
        self.assertEqual(row.nonce_digest, hashlib.sha256(value["nonce"].encode()).hexdigest())
        self.assertNotEqual(row.nonce_digest, value["nonce"])
        self.assertEqual(row.publication, self.preview.publication)
        self.assertEqual(consume_ticket(self.customer.slug, token), (self.customer, None, None))
        self.assertEqual(database.session.query(PreviewTicket).count(), 0)
        self.reject(token)

    def test_actual_wrong_slug_signature_and_identity_never_consume_current_ticket(self):
        token = issue_ticket(self.customer)
        self.reject(token, "other-own-preview")
        for value in [None, "", "tampered", "x" * 2001]:
            with self.subTest(value=value):
                self.reject(value)
        original = self.customer.access_code
        self.customer.access_code = "NewCode001"
        database.session.commit()
        self.reject(token)
        self.customer.access_code = original
        database.session.commit()
        database.session.get(Target, self.customer.target_id).email_approved = False
        database.session.commit()
        self.reject(token)
        self.assertEqual(database.session.query(PreviewTicket).count(), 1)

    def test_actual_ticket_database_expiry_has_no_grace_at_exact_deadline(self):
        for difference in [-1, 0, 1]:
            token = issue_ticket(self.customer)
            value = ticket_serializer().loads(token)
            digest = hashlib.sha256(value["nonce"].encode()).hexdigest()
            row = database.session.query(PreviewTicket).filter_by(nonce_digest=digest).one()
            with self.subTest(microseconds=difference), patch("app.preview_handoff.datetime", wraps=datetime) as clock:
                clock.now.return_value = row.expires_at + timedelta(microseconds=difference)
                if difference < 0:
                    self.assertEqual(consume_ticket(self.customer.slug, token), (self.customer, None, None))
                else:
                    self.reject(token)

    def test_actual_changed_published_release_rejects_previous_ticket(self):
        token = issue_ticket(self.customer)
        release = self.preview.root / self.customer.slug / "releases" / ("000000000002-" + "b" * 40)
        release.mkdir()
        (release / "index.html").write_text("<p>Own next release</p>")
        value = {**json.loads((self.preview.release / ".website-release.json").read_text()), "commit": "b" * 40, "sequence": 2}
        (release / ".website-release.json").write_text(json.dumps(value))
        current = self.preview.root / self.customer.slug / "current"
        current.unlink()
        current.symlink_to("releases/" + release.name)
        self.reject(token)
        self.assertEqual(database.session.query(PreviewTicket).count(), 1)

    def test_actual_admin_password_rotation_invalidates_already_issued_reviewer_ticket(self):
        headers = {"X-CSRF-Token": self.preview.admin_csrf}
        for version in [0, 1]:
            response = self.preview.admin_client.post("/api/admin/preview-password", json={"confirmed": True, "version": version}, headers=headers)
            self.assertEqual(response.status_code, 200)
            if version == 0:
                token = issue_ticket(self.customer, self.preview.admin.id)
        self.reject(token)
        self.assertEqual(database.session.query(PreviewTicket).count(), 1)

    def test_actual_current_reviewer_ticket_succeeds_but_retired_role_cannot_consume_next_ticket(self):
        token = issue_ticket(self.customer, self.preview.admin.id)
        self.assertEqual(consume_ticket(self.customer.slug, token), (self.customer, self.preview.admin.id, 0))
        token = issue_ticket(self.customer, self.preview.admin.id)
        self.preview.admin.role = "RETIRED_TEST"
        database.session.commit()
        self.reject(token)
        self.assertEqual(database.session.query(PreviewTicket).count(), 1)

    def test_actual_ticket_entry_requires_exact_https_host_and_sets_scoped_secure_cookie(self):
        token = issue_ticket(self.customer)
        host = preview_hostname(self.customer.slug)
        browser = self.application.test_client()
        for base in ["http://" + host, "https://other-own.example.invalid"]:
            with self.subTest(base=base):
                response = browser.get(
                    "/preview/enter", base_url=base, query_string={"ticket": token}, headers={"X-Website-Slug": self.customer.slug}
                )
                self.assertEqual(response.status_code, 403)
        response = browser.get(
            "/preview/enter", base_url="https://" + host, query_string={"ticket": token}, headers={"X-Website-Slug": self.customer.slug}
        )
        self.assertEqual((response.status_code, response.headers["Location"]), (303, "/"))
        cookie = response.headers["Set-Cookie"]
        for attribute in ["website_preview=", "Secure", "HttpOnly", "SameSite=Strict", "Max-Age=1209600"]:
            self.assertIn(attribute, cookie)
        self.assertEqual(database.session.query(PreviewTicket).count(), 0)
        response = browser.get("/api/website/authorize", base_url="https://" + host, headers={"X-Website-Slug": self.customer.slug})
        self.assertEqual(response.status_code, 204)
        self.reject(token)

    def test_actual_rotation_between_ticket_consumption_and_cookie_creation_cannot_upgrade_version(self):
        headers = {"X-CSRF-Token": self.preview.admin_csrf}
        route = "/api/admin/preview-password"
        self.assertEqual(self.preview.admin_client.post(route, json={"confirmed": True, "version": 0}, headers=headers).status_code, 200)
        token = issue_ticket(self.customer, self.preview.admin.id)
        consumed = consume_ticket(self.customer.slug, token)
        self.assertEqual(self.preview.admin_client.post(route, json={"confirmed": True, "version": 1}, headers=headers).status_code, 200)
        cookie = preview_session(*consumed)
        self.assertFalse(valid_preview_session(self.customer, cookie))
