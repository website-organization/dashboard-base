from copy import deepcopy

from app.database import database
from app.models import AuditLog, Job, PortalAcceptance, Target
from app.preview_requirements import manual_checks
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualPreviewSecurityCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.preview = ready_preview(self)

    def accept(self):
        return self.client.post(
            "/portal/accept", data={"confirmation_token": self.preview.token, "confirmed": "true", "csrf_token": self.preview.csrf}
        )

    def test_revoked_lead_consent_invalidates_existing_portal_session(self):
        target = database.session.get(Target, self.preview.customer.target_id)
        target.email_approved = False
        database.session.commit()
        self.assertEqual(self.accept().status_code, 401)
        self.assertEqual(database.session.query(PortalAcceptance).count(), 0)

    def test_access_code_rotation_invalidates_session_and_previous_signed_token(self):
        self.preview.customer.access_code = "NewCode001"
        database.session.commit()
        self.assertEqual(self.accept().status_code, 401)
        self.client.get("/portal/login")
        with self.client.session_transaction() as session:
            csrf = session["portal_csrf"]
        self.assertEqual(self.client.post("/portal/login", data={"customer_code": "NewCode001", "csrf_token": csrf}).status_code, 303)
        with self.client.session_transaction() as session:
            self.preview.csrf = session["portal_csrf"]
        self.assertEqual(self.accept().status_code, 403)
        self.assertEqual(database.session.query(PortalAcceptance).count(), 0)

    def test_changed_source_authorization_and_failed_build_checks_prevent_acceptance(self):
        target = database.session.get(Target, self.preview.customer.target_id)
        original = target.url
        target.url = "https://other.example.org"
        database.session.commit()
        self.assertEqual(self.accept().status_code, 409)
        target.url = original
        self.preview.build.review = {**self.preview.build.review, "checks": {**self.preview.build.review["checks"], "media": "FAILED"}}
        database.session.commit()
        self.assertEqual(self.accept().status_code, 409)
        self.assertEqual(database.session.query(PortalAcceptance).count(), 0)

    def test_admin_approval_rejects_incomplete_checks_and_is_idempotent(self):
        selected = self.preview
        body = {
            "build_id": selected.build.id,
            "commit": selected.publication["commit"],
            "sequence": selected.publication["sequence"],
            "confirmed": True,
            "checks": dict.fromkeys(manual_checks, True),
        }
        headers = {"X-CSRF-Token": selected.admin_csrf}
        path = "/api/websites/" + selected.customer.slug + "/approval"
        for changes, status in [
            ({"confirmed": 1}, 400),
            ({"checks": {}}, 400),
            ({"checks": {**body["checks"], "mobile_media": False}}, 400),
            ({"sequence": 2}, 409),
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(selected.admin_client.post(path, json={**deepcopy(body), **changes}, headers=headers).status_code, status)
        self.assertEqual(selected.admin_client.post(path, json=body, headers=headers).status_code, 200)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="APPROVE_PREVIEW").count(), 1)
        self.assertEqual(database.session.query(Job).filter_by(kind="MAIL").count(), 1)
