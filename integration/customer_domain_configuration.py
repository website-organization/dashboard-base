from copy import deepcopy
from unittest.mock import patch

from sqlalchemy import insert, select, text

from app.database import database
from app.domain_requests import request_domain_publish
from app.models import AuditLog, CustomerOrder, Domain, Job
from integration.domain_mutation_fixtures import DomainMutationCase
from integration.fixtures import approved_customer


class ActualCustomerDomainConfigurationCases(DomainMutationCase):
    def test_actual_domain_noop_preserves_state_and_changed_hostname_invalidates_old_dns_without_removing_files(self):
        selected = self.selected
        before = deepcopy(selected.domain.publish_request)
        jobs = database.session.query(Job).count()
        body = self.body(hostname=selected.domain.hostname, confirmed=True)
        response = self.client.post(self.endpoint, json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(selected.domain.publish_request, before)
        self.assertEqual(database.session.query(Job).count(), jobs)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_DOMAIN_CONFIGURED").count(), 0)
        selected.customer.live, selected.domain.tls_ready = True, True
        database.session.commit()
        token, version, generation = selected.domain.verification_token, selected.domain.version, selected.domain.publish_generation
        index = self.production / selected.customer.slug / "releases" / selected.preview.release.name / "index.html"
        content = index.read_bytes()
        response = self.client.post(self.endpoint, json=self.body(hostname="new-own.example.org", confirmed=True))
        self.assertEqual(response.status_code, 200, response.json)
        domain = self.domain()
        self.assertEqual((domain.hostname, domain.version, domain.publish_generation), ("new-own.example.org", version + 1, generation + 1))
        self.assertNotEqual(domain.verification_token, token)
        self.assertEqual((domain.dns_ready, domain.tls_ready, selected.customer.live), (False, False, False))
        self.assertIsNone(domain.dns_result)
        self.assertIsNone(domain.dns_checked_at)
        self.assertFalse(domain.publish_request["intent"]["enabled"])
        self.assertEqual(index.read_bytes(), content)

    def test_actual_domain_first_assignment_uses_version_zero_and_domain_details_require_existing_order(self):
        database.session.delete(self.selected.domain)
        database.session.commit()
        details = self.details()
        self.assertEqual((details["version"], details["hostname"], details["verification_value"]), (0, None, None))
        response = self.client.post(self.endpoint, json=self.body(hostname="first-own.example.org", confirmed=True))
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual((response.json["hostname"], response.json["version"]), ("first-own.example.org", 1))
        self.assertTrue(response.json["verification_value"].startswith("website-project="))
        self.assertEqual(database.session.query(Domain).count(), 1)
        order = database.session.query(CustomerOrder).filter_by(customer_id=self.selected.customer.id).one()
        database.session.delete(order)
        database.session.commit()
        self.assertEqual(self.client.get(self.endpoint).status_code, 409)

    def test_actual_domain_confirmation_rejects_other_session_stale_version_invalid_hostname_and_missing_confirmation(self):
        body = self.body(hostname="next-own.example.org", confirmed=True)
        other = self.application.test_client()
        self.assertEqual(other.post(self.endpoint, json=body).status_code, 403)
        for changes, status in [
            ({"confirmed": False}, 400),
            ({"hostname": "127.0.0.1"}, 400),
            ({"hostname": "https://own.example.org"}, 400),
            ({"version": True}, 403),
            ({"confirmation_token": "bad"}, 403),
        ]:
            with self.subTest(fields=sorted(changes)):
                self.assertEqual(self.client.post(self.endpoint, json={**body, **changes}).status_code, status)
        self.selected.domain.version += 1
        database.session.commit()
        self.assertEqual(self.client.post(self.endpoint, json=body).status_code, 409)
        self.assertNotEqual(self.domain().hostname, body["hostname"])

    def test_actual_domain_duplicate_hostname_and_unknown_customer_do_not_change_existing_assignment(self):
        foreign = approved_customer(2)
        database.session.add(Domain(customer_id=foreign.id, hostname="reserved-own.example.org"))
        database.session.commit()
        before = deepcopy(self.selected.domain.publish_request)
        response = self.client.post(self.endpoint, json=self.body(hostname="reserved-own.example.org", confirmed=True))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.domain().publish_request, before)
        self.assertEqual(self.client.get("/api/customers/Unknown001/domain").status_code, 404)

    def test_actual_domain_unique_constraint_race_preserves_other_committed_owner_and_rolls_back_own_change(self):
        foreign = approved_customer(2)
        foreign_id, hostname = foreign.id, "raced-own.example.org"
        original = self.selected.domain.hostname
        jobs = database.session.query(Job).count()

        def concurrent_owner(customer, domain):
            with database.engine.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout = '2s'"))
                connection.execute(insert(Domain).values(customer_id=foreign_id, hostname=hostname))
            return request_domain_publish(customer, domain)

        with patch("app.customer_domain.request_domain_publish", side_effect=concurrent_owner):
            response = self.client.post(self.endpoint, json=self.body(hostname=hostname, confirmed=True))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.domain().hostname, original)
        self.assertEqual(database.session.scalar(select(Domain.customer_id).where(Domain.hostname == hostname)), foreign_id)
        self.assertEqual(database.session.query(Job).count(), jobs)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_DOMAIN_CONFIGURED").count(), 0)
