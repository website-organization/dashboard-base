import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from app.customer_identity import valid_customer_code
from app.demo_retirement import retirement_payload
from app.website_health import health_record


def health(checked_at, commit="a" * 40):
    return SimpleNamespace(
        checked_at=checked_at,
        commit_sha=commit,
        release_sequence=1,
        url="https://preview.example.invalid",
        status="PASSED",
        result={"failures": []},
    )


class WebsiteCases(unittest.TestCase):
    def test_customer_code_boundary(self):
        self.assertTrue(valid_customer_code("Abcdef_-12"))
        for value in [None, 1234567890, "abcdefghi", "abcdefghijk", "abcdefghi/", "abcdefghi\n"]:
            with self.subTest(value=value):
                self.assertFalse(valid_customer_code(value))

    def test_health_freshness(self):
        publication = {"commit": "a" * 40, "sequence": 1}
        now = datetime.now(UTC)
        self.assertFalse(health_record(health(now - timedelta(hours=23)), publication)["stale"])
        for checked in [now - timedelta(hours=25), now + timedelta(minutes=1)]:
            with self.subTest(checked=checked):
                self.assertTrue(health_record(health(checked), publication)["stale"])

    def test_health_version_and_destination(self):
        record = health(datetime.now(UTC) - timedelta(seconds=1))
        publication = {"commit": "a" * 40, "sequence": 1}
        self.assertFalse(health_record(record, publication, record.url)["stale"])
        self.assertTrue(health_record(record, {**publication, "sequence": 2}, record.url)["stale"])
        self.assertTrue(health_record(record, {**publication, "commit": "b" * 40}, record.url)["stale"])
        self.assertTrue(health_record(record, publication, "https://other.example.invalid")["stale"])

    def test_retirement_payload_scope(self):
        payload = {
            "customer_id": "ABCDEFGH",
            "publication": {"slug": "test-site", "commit": "a" * 40, "sequence": 1, "source_tree": None, "published_at": None},
            "reason": "ADMIN",
            "operation": "b" * 32,
            "state": {"requested_by": 1},
        }
        self.assertEqual(retirement_payload(payload), payload)
        for change in [{"slug": "../other"}, {"sequence": True}, {"commit": "bad"}, {"source_tree": "bad"}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                retirement_payload({**payload, "publication": {**payload["publication"], **change}})
