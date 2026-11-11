from datetime import timedelta
from unittest.mock import patch

from app.database import database
from app.demo_access import demo_accessible, matches_customer_password, preview_deadline, preview_serializer, preview_session, valid_preview_session
from app.models import CustomerSubscription, Target
from app.payment_reconciliation import match_payments
from app.preview_health_access import health_authorization, valid_health_authorization
from integration.fixtures import approved_customer
from integration.payment_fixtures import booked_transaction, confirmed_invoice
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualDemoSessionCases(IntegrationCase):
    def test_actual_customer_token_binds_identity_and_current_consent(self):
        first, second = approved_customer(1), approved_customer(2)
        token = preview_session(first)
        self.assertTrue(valid_preview_session(first, token))
        self.assertFalse(valid_preview_session(second, token))
        original = first.access_code
        first.access_code = "NewCode001"
        database.session.commit()
        self.assertFalse(valid_preview_session(first, token))
        self.assertFalse(matches_customer_password(first, original))
        self.assertTrue(matches_customer_password(first, first.access_code))
        database.session.get(Target, first.target_id).email_approved = False
        database.session.commit()
        self.assertFalse(valid_preview_session(first, preview_session(first)))
        self.assertFalse(matches_customer_password(first, first.access_code))

    def test_actual_signed_token_rejects_expiry_bad_signature_and_wrong_payload_classes(self):
        customer = approved_customer(1)
        with patch("itsdangerous.timed.time.time", return_value=1_000_000_000):
            token = preview_session(customer)
        for seconds, accepted in [(1209599, True), (1209600, True), (1209601, False), (-1, False)]:
            with self.subTest(seconds=seconds), patch("itsdangerous.timed.time.time", return_value=1_000_000_000 + seconds):
                self.assertEqual(valid_preview_session(customer, token), accepted)
        for value in [None, True, "", "tampered", "x" * 2001]:
            with self.subTest(token_type=type(value).__name__):
                self.assertFalse(valid_preview_session(customer, value))
        for payload in [None, [], "own", {}, {"slug": customer.slug, "identity": "wrong"}, {"slug": customer.slug, "reviewer": True}]:
            with self.subTest(payload=payload):
                self.assertFalse(valid_preview_session(customer, preview_serializer().dumps(payload)))

    def test_actual_preview_authorization_checks_bearer_cookie_and_exact_release_path(self):
        preview = ready_preview(self)
        customer = preview.customer
        headers = {"X-Website-Slug": customer.slug}
        self.assertEqual(self.client.get("/api/website/authorize", headers=headers).status_code, 401)
        bearer = {**headers, "Authorization": "Bearer " + customer.access_code}
        response = self.client.get("/api/website/authorize", headers=bearer)
        self.assertEqual((response.status_code, response.headers["X-Website-Slug"]), (204, customer.slug))
        release = response.headers["X-Website-Release"]
        self.assertEqual(
            self.client.get("/api/website/authorize", headers={**bearer, "X-Website-Uri": f"/_releases/{release}/own.css"}).status_code, 204
        )
        wrong = release.replace("000000000001", "000000000002")
        self.assertEqual(
            self.client.get("/api/website/authorize", headers={**bearer, "X-Website-Uri": f"/_releases/{wrong}/own.css"}).status_code, 403
        )
        self.client.set_cookie("website_preview", preview_session(customer))
        self.assertEqual(self.client.get("/api/website/authorize", headers=headers).status_code, 204)
        database.session.get(Target, customer.target_id).consent_at = None
        database.session.commit()
        self.assertEqual(self.client.get("/api/website/authorize", headers=headers).status_code, 401)
        self.assertEqual(self.client.get("/api/website/authorize", headers=bearer).status_code, 401)

    def test_actual_demo_deadline_excludes_exact_end_and_accepted_preview(self):
        preview = ready_preview(self)
        customer = preview.customer
        end = customer.demo_expires_at
        for difference, allowed in [(-1, True), (0, False), (1, False)]:
            with self.subTest(microseconds=difference):
                self.assertEqual(demo_accessible(customer, preview.publication, now=end + timedelta(microseconds=difference)), allowed)
        response = self.client.post("/portal/accept", data={"confirmation_token": preview.token, "confirmed": "true", "csrf_token": preview.csrf})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(demo_accessible(customer, preview.publication))
        self.assertEqual(self.client.get("/api/website/authorize", headers={"X-Website-Slug": customer.slug}).status_code, 403)

    def test_actual_health_access_expires_at_ninety_seconds_and_binds_release_and_consent(self):
        preview = ready_preview(self)
        customer, publication = preview.customer, preview.publication
        with patch("itsdangerous.timed.time.time", return_value=1_000_000_000):
            authorization = health_authorization(customer, publication)
        token = authorization.removeprefix("Health ")
        for seconds, allowed in [(89, True), (90, True), (91, False)]:
            with self.subTest(seconds=seconds), patch("itsdangerous.timed.time.time", return_value=1_000_000_000 + seconds):
                self.assertEqual(valid_health_authorization(customer, publication, token), allowed)
                status = self.client.get(
                    "/api/website/authorize", headers={"X-Website-Slug": customer.slug, "Authorization": authorization}
                ).status_code
                self.assertEqual(status, 204 if allowed else 401)
        authorization = health_authorization(customer, publication)
        token = authorization.removeprefix("Health ")
        self.assertFalse(valid_health_authorization(customer, {**publication, "sequence": publication["sequence"] + 1}, token))
        database.session.get(Target, customer.target_id).email_approved = False
        database.session.commit()
        self.assertFalse(valid_health_authorization(customer, publication, token))
        with self.assertRaises(ValueError):
            health_authorization(customer, publication)

    def test_actual_only_current_verified_payment_extends_demo_deadline(self):
        customer, _, invoice = confirmed_invoice()
        initial = preview_deadline(customer, None)
        booked_transaction(1)
        match_payments({})
        subscription = database.session.get(CustomerSubscription, customer.id)
        self.assertEqual(invoice.status, "PAID")
        self.assertGreater(subscription.paid_until, initial)
        self.assertEqual(preview_deadline(customer, None), subscription.paid_until)
        booked_transaction(2, amount="-150.00", day=3)
        match_payments({})
        self.assertEqual(invoice.status, "REVERSED")
        self.assertEqual(preview_deadline(customer, None), initial)
