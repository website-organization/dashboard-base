import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from app.domain_state import current_domain_dns


class DomainDnsFreshnessCases(unittest.TestCase):
    def test_domain_dns_freshness_has_exact_one_hour_and_five_second_future_boundaries(self):
        now = datetime(2026, 11, 12, 12, tzinfo=UTC)
        domain = SimpleNamespace(dns_ready=True, dns_checked_at=now, dns_result={"status": "PASSED"})
        with patch("app.domain_state.datetime") as clock:
            clock.now.return_value = now
            for offset, expected in [
                (timedelta(hours=-1, microseconds=-1), False),
                (timedelta(hours=-1), True),
                (timedelta(hours=-1, microseconds=1), True),
                (timedelta(seconds=5, microseconds=-1), True),
                (timedelta(seconds=5), True),
                (timedelta(seconds=5, microseconds=1), False),
            ]:
                domain.dns_checked_at = now + offset
                with self.subTest(offset=str(offset)):
                    self.assertEqual(current_domain_dns(domain), expected)
            domain.dns_checked_at = now
            for result in [None, [], {}, {"status": "FAILED"}, {"status": []}]:
                domain.dns_result = result
                with self.subTest(result=result):
                    self.assertFalse(current_domain_dns(domain))
            domain.dns_result = {"status": "PASSED"}
            domain.dns_ready = False
            self.assertFalse(current_domain_dns(domain))
            domain.dns_ready, domain.dns_checked_at = True, None
            self.assertFalse(current_domain_dns(domain))
