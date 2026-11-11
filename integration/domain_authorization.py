from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.database import database
from app.hosting_permit import permit_signature, reservation_permit
from app.models import HostingReservation
from integration.domain_fixtures import authorization_url, ready_domain
from integration.support import IntegrationCase


class ActualDomainAuthorizationCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = ready_domain(self)

    def test_current_pending_and_confirmed_permit_authorize_exact_record_without_mutation(self):
        selected = self.selected
        request = deepcopy(selected.domain.publish_request)
        for state in ["PENDING", "CONFIRMED"]:
            with self.subTest(state=state):
                selected.reservation.state = state
                database.session.commit()
                self.assertEqual(self.client.get(authorization_url(selected)).status_code, 204)
                self.assertEqual(selected.domain.publish_request, request)
                self.assertEqual(database.session.query(HostingReservation).count(), 1)
        selected.reservation.state = "RELEASED"
        database.session.commit()
        self.assertEqual(self.client.get(authorization_url(selected)).status_code, 403)

    def test_missing_malformed_or_foreign_proof_and_digest_are_denied(self):
        selected = self.selected
        for changes in [
            {"proof": ""},
            {"proof": "g" * 64},
            {"proof": "A" * 64},
            {"proof": "a" * 63},
            {"proof": "0" * 64},
            {"digest": ""},
            {"digest": "g" * 64},
            {"digest": "a" * 65},
            {"digest": "0" * 64},
            {"identifier": 2147483647},
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(self.client.get(authorization_url(selected, **changes)).status_code, 403)
        self.assertEqual(self.client.get(authorization_url(selected)).status_code, 204)

    def test_signature_binds_every_capacity_and_customer_release_identity(self):
        selected = self.selected
        values = {key: value for key, value in selected.record["capacity"].items() if key != "authorization"}
        self.assertEqual(permit_signature(selected.reservation, values), selected.proof)
        for key in values:
            with self.subTest(field=key):
                self.assertNotEqual(permit_signature(selected.reservation, {**values, key: values[key] + 1}), selected.proof)
        for field, value in [("server_id", "server2"), ("customer_id", "other-customer"), ("release", "other-release")]:
            previous = getattr(selected.reservation, field)
            try:
                setattr(selected.reservation, field, value)
                with self.subTest(field=field):
                    self.assertNotEqual(permit_signature(selected.reservation, values), selected.proof)
            finally:
                setattr(selected.reservation, field, previous)

    def test_current_payment_dns_and_exact_domain_intent_are_required(self):
        selected = self.selected
        changes = [
            (selected.invoice, "status", "PARTIAL"),
            (selected.invoice, "payment_checked_at", None),
            (selected.domain, "dns_ready", False),
            (selected.domain, "dns_result", {"status": "FAILED"}),
            (selected.domain, "dns_checked_at", datetime.now(UTC) - timedelta(hours=1, seconds=1)),
            (selected.domain, "hostname", "other-domain.example.org"),
            (selected.domain, "verification_token", "changed-own-token"),
            (selected.domain, "publish_generation", selected.domain.publish_generation + 1),
            (selected.domain, "publish_commit", None),
            (selected.server, "version", selected.server.version + 1),
        ]
        for target, field, value in changes:
            previous = getattr(target, field)
            try:
                setattr(target, field, value)
                database.session.commit()
                with self.subTest(field=field, value=value):
                    self.assertEqual(self.client.get(authorization_url(selected)).status_code, 403)
            finally:
                setattr(target, field, previous)
                database.session.commit()
        self.assertEqual(self.client.get(authorization_url(selected)).status_code, 204)

    def test_changed_artifact_capacity_release_and_customer_binding_cannot_reuse_proof(self):
        selected = self.selected
        request = deepcopy(selected.domain.publish_request)
        for changes in [
            {"artifact": {**request["artifact"], "archive_sha256": "0" * 64}},
            {"capacity": {**request["capacity"], "artifact_bytes": request["capacity"]["artifact_bytes"] + 1}},
            {"capacity": None},
            {"artifact": None},
        ]:
            selected.domain.publish_request = {**deepcopy(request), **changes}
            database.session.commit()
            with self.subTest(changes=changes):
                self.assertEqual(self.client.get(authorization_url(selected)).status_code, 403)
        selected.domain.publish_request = request
        selected.reservation.release = "000000000002-" + "a" * 40
        database.session.commit()
        self.assertEqual(self.client.get(authorization_url(selected)).status_code, 403)
        selected.reservation.release = "000000000001-" + "a" * 40
        selected.customer.hosting_server_id = None
        database.session.commit()
        self.assertEqual(self.client.get(authorization_url(selected)).status_code, 403)

    def test_job_lifecycle_and_current_measured_reserves_control_authorization(self):
        selected = self.selected
        for status, expected in [("PENDING", 204), ("RUNNING", 204), ("DONE", 403), ("FAILED", 403), ("CANCELLED", 403)]:
            selected.job.status = status
            database.session.commit()
            with self.subTest(status=status):
                self.assertEqual(self.client.get(authorization_url(selected)).status_code, expected)
        selected.job.status = "PENDING"
        previous = selected.server.measured_at
        for field, value in [("measured_at", datetime.now(UTC) - timedelta(minutes=3)), ("last_error", "Own measurement fault")]:
            original = getattr(selected.server, field)
            setattr(selected.server, field, value)
            database.session.commit()
            with self.subTest(field=field):
                self.assertEqual(self.client.get(authorization_url(selected)).status_code, 403)
            setattr(selected.server, field, original)
        selected.server.measured_at = previous
        database.session.commit()
        self.assertEqual(self.client.get(authorization_url(selected)).status_code, 204)
        self.assertEqual(reservation_permit(selected.reservation), selected.record["capacity"])
