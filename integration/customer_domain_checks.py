from copy import deepcopy
from unittest.mock import patch

from app.database import database
from app.models import AuditLog, Domain, Invoice
from integration.domain_mutation_fixtures import DomainMutationCase


class ActualCustomerDomainCheckCases(DomainMutationCase):
    def test_actual_dns_check_records_success_then_failure_and_closes_live_access_without_changing_release_files(self):
        selected = self.selected
        index = self.production / selected.customer.slug / "releases" / selected.preview.release.name / "index.html"
        content = index.read_bytes()
        version = selected.domain.version
        with patch("app.customer_domain.inspect_domain_dns", return_value=self.dns_result()) as boundary:
            response = self.client.post(self.endpoint + "/check", json=self.body())
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual((response.json["dns_ready"], response.json["version"]), (True, version + 1))
        self.assertEqual(boundary.call_args.args[:2], (selected.domain.hostname, selected.domain.verification_token))
        selected.customer.live, selected.domain.tls_ready = True, True
        database.session.commit()
        with patch("app.customer_domain.inspect_domain_dns", return_value=self.dns_result(False)):
            response = self.client.post(self.endpoint + "/check", json=self.body())
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual((response.json["dns_ready"], response.json["tls_ready"], response.json["live"]), (False, False, False))
        self.assertEqual(response.json["version"], version + 2)
        self.assertEqual(index.read_bytes(), content)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_DOMAIN_DNS_PASSED").count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_DOMAIN_DNS_FAILED").count(), 1)

    def test_actual_dns_check_rejects_committed_concurrent_domain_change_without_overwriting_it(self):
        before = deepcopy(self.selected.domain.dns_result)
        version = self.selected.domain.version
        identifier = self.domain_id

        def boundary(*arguments):
            self.concurrent(Domain, identifier, hostname="concurrently-changed.example.org", version=version + 1)
            return self.dns_result()

        with patch("app.customer_domain.inspect_domain_dns", side_effect=boundary):
            response = self.client.post(self.endpoint + "/check", json=self.body())
        self.assertEqual(response.status_code, 409)
        domain = self.domain()
        self.assertEqual((domain.hostname, domain.version), ("concurrently-changed.example.org", version + 1))
        self.assertEqual(domain.dns_result, before)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_DOMAIN_DNS_PASSED").count(), 0)

    def test_actual_dns_check_rechecks_concurrently_revoked_payment_and_preserves_previous_dns_result(self):
        before = deepcopy(self.selected.domain.dns_result)
        version = self.selected.domain.version
        identifier = self.invoice_id

        def boundary(*arguments):
            self.concurrent(Invoice, identifier, status="PARTIAL")
            return self.dns_result()

        with patch("app.customer_domain.inspect_domain_dns", side_effect=boundary):
            response = self.client.post(self.endpoint + "/check", json=self.body())
        self.assertEqual(response.status_code, 409)
        self.assertEqual((self.domain().version, self.domain().dns_result), (version, before))
        self.assertEqual(database.session.get(Invoice, identifier).status, "PARTIAL")
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_DOMAIN_DNS_PASSED").count(), 0)

    def test_actual_dns_check_needs_current_payment_and_real_hosting_capacity_before_external_lookup(self):
        selected = self.selected
        selected.invoice.status = "PARTIAL"
        database.session.commit()
        with patch("app.customer_domain.inspect_domain_dns") as boundary:
            self.assertEqual(self.client.post(self.endpoint + "/check", json=self.body()).status_code, 409)
            selected.invoice.status, selected.server.last_error = "PAID", "Own unavailable measurement"
            database.session.commit()
            self.assertEqual(self.client.post(self.endpoint + "/check", json=self.body()).status_code, 409)
            boundary.assert_not_called()
        self.assertEqual(self.domain().publish_state, "WAITING_CAPACITY")
