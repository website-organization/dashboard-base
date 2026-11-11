from copy import deepcopy
from types import SimpleNamespace

from hypothesis import given, settings, strategies

from app.hosting_assessment import classify_resources, recovered_assessment
from app.hosting_capacity import allocation_rank, fits_capacity, production_server, reservation_bytes
from app.hosting_policy import megabyte, operating_headroom, percentile
from app.unit_result import DetailedCase


def capacity_fixture():
    resources = {
        "cpu_average": 0.1,
        "cpu_reserved_ratio": 0,
        "cpu_current": 0.1,
        "ram_available_p05_bytes": 1024 * megabyte,
        "ram_reserved_bytes": 0,
        "ram_operating_bytes": 256 * megabyte,
        "ram_total_bytes": 2048 * megabyte,
        "ram_current_available_bytes": 1024 * megabyte,
        "network_p95_bps": 0,
        "network_reserved_bps": 0,
        "bandwidth_ceiling_bps": 1000000000,
    }
    return {
        "available_bytes": 10000 * megabyte,
        "disk_growth_bytes_per_day": None,
        "reference_release_bytes": 64 * megabyte + 2,
        "total_bytes": 20000 * megabyte,
        "disk_ratio": 0.2,
        "assessment": {"state": "AVAILABLE", "resources": resources},
    }


class HostingRuleCases(DetailedCase):
    def test_preview_and_dashboard_excluded(self):
        for server, expected in [
            (None, False),
            (SimpleNamespace(role="PREVIEW", ipv4="31.70.152.194"), False),
            (SimpleNamespace(role="PRODUCTION", ipv4="31.70.152.194"), False),
            (SimpleNamespace(role="PRODUCTION", ipv4="213.165.93.96"), True),
        ]:
            with self.subTest(server=server):
                self.assertEqual(production_server(server), expected)

    def test_reservation_size_boundaries(self):
        for value in [None, True, 0, -1, 1.0, "1", 256 * megabyte + 1]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                reservation_bytes(value)
        self.assertEqual(reservation_bytes(1), 64 * megabyte + 2)
        self.assertEqual(reservation_bytes(256 * megabyte), 576 * megabyte)

    @settings(max_examples=150, derandomize=True, database=None, deadline=None)
    @given(size=strategies.integers(min_value=1, max_value=256 * megabyte), extra=strategies.integers(min_value=0, max_value=1000000))
    def test_capacity_storage_and_reserve_invariants(self, size, extra):
        with self.example(artifact_bytes=size, extra_bytes=extra):
            required = reservation_bytes(size)
            self.assertGreaterEqual(required, size * 2 + 64 * megabyte)
            details = capacity_fixture()
            details["available_bytes"] = required - 1
            self.assertFalse(fits_capacity(details, size))
            details["available_bytes"] = required + extra
            self.assertTrue(fits_capacity(details, size))
            self.assertEqual(details["available_bytes"] - required, extra)

    def test_cpu_memory_network_exact_admission_boundaries(self):
        examples = [
            ("cpu_average", 0.749999, True),
            ("cpu_average", 0.75, False),
            ("cpu_average", 0.750001, False),
            ("ram_available_p05_bytes", 320 * megabyte - 1, False),
            ("ram_available_p05_bytes", 320 * megabyte, True),
            ("ram_available_p05_bytes", 320 * megabyte + 1, True),
        ]
        transfer = megabyte * 8 / 60
        examples.extend(
            ("network_p95_bps", value, expected)
            for value, expected in [(800000000 - transfer - 1, True), (800000000 - transfer, False), (800000000 - transfer + 1, False)]
        )
        for field, value, expected in examples:
            with self.subTest(field=field, value=value):
                details = capacity_fixture()
                details["assessment"]["resources"][field] = value
                self.assertEqual(fits_capacity(details, megabyte), expected)

    def test_unknown_fault_and_transient_busy_reject_publication(self):
        self.assertFalse(fits_capacity(None, 1))
        for state in ["UNKNOWN", "FAULT", "BUSY"]:
            with self.subTest(state=state):
                details = capacity_fixture()
                details["assessment"]["state"] = state
                self.assertFalse(fits_capacity(details, 1))
        for state in ["AVAILABLE", "PREPARE", "EXHAUSTED"]:
            with self.subTest(state=state):
                details = capacity_fixture()
                details["assessment"]["state"] = state
                self.assertTrue(fits_capacity(details, 1))

    def test_warning_stop_and_spike_are_distinct(self):
        for field, value, expected in [
            ("cpu_average", 0.649999, "AVAILABLE"),
            ("cpu_average", 0.65, "PREPARE"),
            ("cpu_average", 0.8, "EXHAUSTED"),
            ("cpu_current", 0.95, "BUSY"),
            ("network_p95_bps", 600000000, "PREPARE"),
            ("network_p95_bps", 800000000, "EXHAUSTED"),
        ]:
            with self.subTest(field=field, value=value):
                details = capacity_fixture()
                resources = details["assessment"]["resources"]
                resources[field] = value
                self.assertEqual(classify_resources(details, resources)[0], expected)

    def test_recovery_requires_hysteresis_and_all_reserves(self):
        details = capacity_fixture()
        original = deepcopy(details)
        self.assertTrue(recovered_assessment(details, details["assessment"]))
        for field, value in [("cpu_average", 0.55), ("network_p95_bps", 500000000), ("ram_available_p05_bytes", 384 * megabyte)]:
            with self.subTest(field=field):
                changed = deepcopy(details)
                changed["assessment"]["resources"][field] = value
                self.assertFalse(recovered_assessment(changed, changed["assessment"]))
        self.assertFalse(recovered_assessment({**details, "disk_ratio": 0.8}, details["assessment"]))
        self.assertEqual(details, original)

    def test_ranking_uses_limiting_resource_then_storage(self):
        server = SimpleNamespace(id=2)
        details = capacity_fixture()
        first = allocation_rank(server, details)
        details["assessment"]["resources"]["cpu_average"] = 0.9
        self.assertLess(allocation_rank(server, details), first)
        self.assertEqual(first[1:], (details["available_bytes"], server.id))

    def test_operating_reserve_and_nearest_rank_percentile(self):
        for total, expected in [(0, 512 * megabyte), (10240 * megabyte, 512 * megabyte), (100000 * megabyte, 2048 * megabyte)]:
            with self.subTest(total=total):
                self.assertEqual(operating_headroom(total), expected)
        self.assertIsNone(percentile([]))
        self.assertEqual(percentile([9, 1, 5]), 9)
        self.assertEqual(percentile(list(range(1, 101)), 0.95), 95)
