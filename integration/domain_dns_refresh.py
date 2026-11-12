from copy import deepcopy
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from app.build_progress import JobLeaseLost
from app.database import database
from app.domain_progress import DomainSuperseded
from app.domain_refresh import refresh_publication_dns
from app.models import Domain, Job
from integration.domain_fixtures import claim_domain
from integration.domain_mutation_fixtures import DomainMutationCase


class ActualDomainDnsRefreshCases(DomainMutationCase):
    def stale(self):
        self.selected.domain.dns_checked_at = datetime.now(UTC) - timedelta(hours=2)
        database.session.commit()

    def test_actual_publication_dns_refresh_skips_current_or_disabled_intent_without_external_lookup(self):
        version = self.selected.domain.version
        with patch("app.domain_refresh.inspect_domain_dns") as boundary:
            refresh_publication_dns(self.selected.payload)
            request = deepcopy(self.selected.domain.publish_request)
            self.selected.domain.publish_request = {**request, "intent": {**request["intent"], "enabled": False}}
            self.stale()
            refresh_publication_dns(self.selected.payload)
            boundary.assert_not_called()
        self.assertEqual(self.domain().version, version)

    def test_actual_stale_publication_dns_refresh_updates_success_and_failed_ownership_queues_new_disabled_generation(self):
        selected = self.selected
        claim_domain(self, selected)
        version, generation = selected.domain.version, selected.domain.publish_generation
        self.stale()
        with patch("app.domain_refresh.inspect_domain_dns", return_value=self.dns_result()):
            refresh_publication_dns(selected.payload)
        self.assertEqual((self.domain().dns_ready, self.domain().version), (True, version + 1))
        self.assertEqual(self.domain().publish_generation, generation)
        self.stale()
        with patch("app.domain_refresh.inspect_domain_dns", return_value=self.dns_result(False)):
            refresh_publication_dns(selected.payload)
        self.assertEqual((self.domain().dns_ready, self.domain().version, self.domain().publish_generation), (False, version + 2, generation + 1))
        self.assertFalse(self.domain().publish_request["intent"]["enabled"])
        self.assertFalse(selected.customer.live)

    def test_actual_dns_refresh_rejects_concurrent_version_without_overwriting_committed_change(self):
        self.stale()
        version = self.selected.domain.version
        identifier = self.domain_id
        before = deepcopy(self.selected.domain.dns_result)

        def boundary(*arguments):
            self.concurrent(Domain, identifier, version=version + 1)
            return self.dns_result()

        with patch("app.domain_refresh.inspect_domain_dns", side_effect=boundary), self.assertRaises(DomainSuperseded):
            refresh_publication_dns(self.selected.payload)
        self.assertEqual((self.domain().version, self.domain().dns_result), (version + 1, before))

    def test_actual_dns_refresh_lost_job_lease_prevents_any_result_or_version_write(self):
        claim_domain(self, self.selected)
        self.stale()
        version = self.selected.domain.version
        identifier = self.selected.job.id

        def boundary(*arguments):
            self.concurrent(Job, identifier, lease_token="f" * 32)
            return self.dns_result()

        with patch("app.domain_refresh.inspect_domain_dns", side_effect=boundary), self.assertRaises(JobLeaseLost):
            refresh_publication_dns(self.selected.payload)
        self.assertEqual(self.domain().version, version)
