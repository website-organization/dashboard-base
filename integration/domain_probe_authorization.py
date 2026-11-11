import base64
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from itsdangerous import URLSafeTimedSerializer

from app.database import database
from app.domain_probe import probe_context, valid_domain_probe
from app.models import AuditLog
from integration.domain_probe_fixtures import DomainProbeCase, probe_header


class ActualDomainProbeAuthorizationCases(DomainProbeCase):
    def test_actual_probe_signature_binds_domain_generation_host_and_release_without_mutating_intent(self):
        selected = self.selected
        context = probe_context(selected.domain)
        expected = {
            "domain_id": selected.domain.id,
            "generation": selected.domain.publish_generation,
            "hostname": selected.domain.hostname,
            "commit": "a" * 40,
            "sequence": 1,
        }
        self.assertEqual(context, expected)
        before = deepcopy(selected.domain.publish_request)
        self.assertEqual(valid_domain_probe(selected.customer, selected.domain, self.header()), selected.preview.publication)
        for field, value in [
            ("domain_id", selected.domain.id + 1),
            ("generation", selected.domain.publish_generation + 1),
            ("hostname", "other.example.org"),
            ("commit", "f" * 40),
            ("sequence", 2),
        ]:
            with self.subTest(field=field):
                self.assertIsNone(valid_domain_probe(selected.customer, selected.domain, self.header({**context, field: value})))
        for context in [{}, [], False, "own-invalid-context"]:
            with self.subTest(context=context):
                self.assertIsNone(valid_domain_probe(selected.customer, selected.domain, self.header(context)))
        self.assertEqual(selected.domain.publish_request, before)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_DOMAIN_LIVE").count(), 0)

    def test_actual_probe_expiry_is_exact_at_three_hundred_seconds_and_rejects_wrong_key_salt_or_headers(self):
        selected = self.selected
        issued = int(datetime.now(UTC).timestamp())
        header = self.header(issued=issued)
        for age in [-1, 299, 300, 301]:
            with self.subTest(age=age), patch("itsdangerous.timed.TimestampSigner.get_timestamp", return_value=issued + age):
                result = valid_domain_probe(selected.customer, selected.domain, header)
                self.assertEqual(result, selected.preview.publication if 0 <= age <= 300 else None)
        wrong_salt = URLSafeTimedSerializer(self.application.config["DOMAIN_DEPLOYMENT_KEY"], salt="other")
        for index, header in enumerate(
            [
                "",
                "Bearer own",
                "Basic ",
                "Basic not-base64",
                "Basic " + base64.b64encode(b"\xff:own").decode(),
                probe_header("x" * 2001),
                probe_header("own", username="other"),
                probe_header(URLSafeTimedSerializer(b"wrong-own-key", salt="domain-route-probe-v1").dumps(probe_context(selected.domain))),
                probe_header(wrong_salt.dumps(probe_context(selected.domain))),
            ]
        ):
            with self.subTest(case=index, header_type=header.split(" ", 1)[0]):
                self.assertIsNone(valid_domain_probe(selected.customer, selected.domain, header))

    def test_actual_probe_requires_current_payment_dns_enabled_intent_and_same_verification_secret(self):
        selected = self.selected
        header = self.header()
        for row, field, value in [
            (selected.invoice, "status", "PARTIAL"),
            (selected.invoice, "payment_checked_at", None),
            (selected.domain, "dns_ready", False),
            (selected.domain, "dns_result", {"status": "FAILED"}),
            (selected.domain, "dns_checked_at", datetime.now(UTC) - timedelta(hours=1, seconds=1)),
            (selected.domain, "verification_token", "changed-own-token"),
            (selected.customer, "slug", "foreign-own-slug"),
        ]:
            original = getattr(row, field)
            setattr(row, field, value)
            database.session.commit()
            with self.subTest(field=field):
                self.assertIsNone(valid_domain_probe(selected.customer, selected.domain, header))
            setattr(row, field, original)
            database.session.commit()
        request = deepcopy(selected.domain.publish_request)
        selected.domain.publish_request = {**request, "intent": {**request["intent"], "enabled": False}}
        database.session.commit()
        self.assertIsNone(valid_domain_probe(selected.customer, selected.domain, header))
        selected.domain.publish_request = request
        database.session.commit()
        self.assertEqual(valid_domain_probe(selected.customer, selected.domain, header), selected.preview.publication)

    def test_actual_production_authorization_route_returns_only_exact_slug_and_release_before_public_activation(self):
        selected = self.selected
        before = deepcopy(selected.domain.publish_request)
        response = self.authorization()
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.headers["X-Website-Slug"], selected.customer.slug)
        self.assertEqual(response.headers["X-Website-Release"], selected.preview.release.name)
        for changes in [
            {"Authorization": ""},
            {"Authorization": "Basic invalid"},
            {"X-Website-Host": "other.example.org"},
            {"X-Website-Slug": "foreign-slug"},
            {"X-Website-Uri": "/_releases/000000000002-" + "a" * 40 + "/own.png"},
            {"X-Website-Uri": "/_releases/000000000001-" + "f" * 40 + "/own.png"},
        ]:
            with self.subTest(fields=sorted(changes)):
                self.assertEqual(self.authorization(**changes).status_code, 403)
        self.assertFalse(selected.customer.live)
        self.assertFalse(selected.domain.tls_ready)
        self.assertIsNone(selected.domain.active_publication)
        self.assertEqual(selected.domain.publish_request, before)
