from copy import deepcopy
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from app.hosting_measurement import validate_measurement
from app.test_cases.measurement_fixtures import MeasurementCase


class HostingMeasurementCases(MeasurementCase):
    def test_measurement_requires_exact_server_identity_version_and_fields(self):
        original = deepcopy(self.value)
        self.assertEqual(validate_measurement(self.value, self.server).isoformat(), self.value["observed_at"])
        legacy = {key: value for key, value in self.value.items() if key != "resources"}
        self.assertIsNotNone(validate_measurement({**legacy, "version": 1}, self.server))
        for changes in [
            {"version": True},
            {"version": 3},
            {"server_id": "server2"},
            {"ipv4": "31.70.152.194"},
            {"ipv4": "127.0.0.1"},
            {"extra": "own"},
            {"boot_id": "invalid"},
            {"boot_id": None},
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_measurement({**self.value, **changes}, self.server)
        for field in self.value:
            with self.subTest(missing=field), self.assertRaises(ValueError):
                validate_measurement({key: value for key, value in self.value.items() if key != field}, self.server)
        for value in [None, [], True, 1, "own"]:
            with self.subTest(container=value), self.assertRaises(ValueError):
                validate_measurement(value, self.server)
        self.assertEqual(self.value, original)

    def test_measurement_disk_and_uptime_quantities_reject_inconsistent_nonfinite_or_wrong_types(self):
        for field in ["total_bytes", "used_bytes", "free_bytes", "website_count"]:
            for invalid in [None, True, -1, 1.5, "1", 2**63]:
                with self.subTest(field=field, invalid=invalid), self.assertRaises(ValueError):
                    validate_measurement({**self.value, field: invalid}, self.server)
        for changes in [{"total_bytes": 0}, {"used_bytes": self.value["total_bytes"]}, {"free_bytes": self.value["total_bytes"]}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_measurement({**self.value, **changes}, self.server)
        for value in [None, True, 0, -1, float("nan"), float("inf"), "100"]:
            with self.subTest(uptime=value), self.assertRaises(ValueError):
                validate_measurement({**self.value, "uptime_seconds": value}, self.server)
        for value in [0.01, 1, 10000.5]:
            with self.subTest(uptime=value):
                self.assertIsNotNone(validate_measurement({**self.value, "uptime_seconds": value}, self.server))

    def test_measurement_freshness_has_exact_past_future_and_timezone_boundaries(self):
        now = datetime(2026, 11, 11, 12, tzinfo=UTC)
        with patch("app.hosting_measurement.datetime", wraps=datetime) as clock:
            clock.now.return_value = now
            for seconds in [-121, -120, -119, 0, 5, 6]:
                value = {**self.value, "observed_at": (now + timedelta(seconds=seconds)).isoformat()}
                with self.subTest(seconds=seconds):
                    if -120 <= seconds <= 5:
                        self.assertEqual(validate_measurement(value, self.server), now + timedelta(seconds=seconds))
                    else:
                        with self.assertRaises(ValueError):
                            validate_measurement(value, self.server)
            for value in ["2026-11-11T12:00:00", "invalid", None]:
                with self.subTest(time=value), self.assertRaises((ValueError, TypeError)):
                    validate_measurement({**self.value, "observed_at": value}, self.server)

    def test_measured_website_count_matches_actual_slugs_and_release_identifiers(self):
        release = "000000000001-" + "a" * 40
        valid = {**self.value, "website_count": 1, "websites": {"own-site": {"releases": [release]}}}
        self.assertIsNotNone(validate_measurement(valid, self.server))
        for websites, count in [
            ({}, 1),
            ({"own-site": {"releases": []}}, 1),
            ({"../foreign": {"releases": [release]}}, 1),
            ({"Own": {"releases": [release]}}, 1),
            ({"a" * 81: {"releases": [release]}}, 1),
            ({"own-site": {"releases": ["bad"]}}, 1),
            ({"own-site": {"releases": [True]}}, 1),
            ({"own-site": {"releases": release}}, 1),
            ({"own-site": {"releases": [release], "extra": True}}, 1),
            ([], 0),
        ]:
            with self.subTest(websites=websites, count=count), self.assertRaises(ValueError):
                validate_measurement({**self.value, "website_count": count, "websites": websites}, self.server)

    def test_measured_network_counters_and_external_interfaces_have_exact_limits(self):
        for counter in [0, 2**64 - 1]:
            value = {**self.value, "network": {**self.value["network"], "rx_bytes": counter, "tx_bytes": counter}}
            with self.subTest(counter=counter):
                self.assertIsNotNone(validate_measurement(value, self.server))
        for changes in [{"rx_bytes": -1}, {"tx_bytes": 2**64}, {"rx_bytes": True}, {"tx_bytes": 1.5}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_measurement({**self.value, "network": {**self.value["network"], **changes}}, self.server)
        for interfaces in [[], ["lo"], ["a" * 16], [None], "eth0", ["eth0"] * 33]:
            with self.subTest(interfaces=interfaces), self.assertRaises(ValueError):
                validate_measurement({**self.value, "network": {**self.value["network"], "interfaces": interfaces}}, self.server)
        for interfaces in [["a" * 15], [f"eth{index}" for index in range(32)]]:
            with self.subTest(interfaces=interfaces):
                self.assertIsNotNone(
                    validate_measurement({**self.value, "network": {**self.value["network"], "interfaces": interfaces}}, self.server)
                )
