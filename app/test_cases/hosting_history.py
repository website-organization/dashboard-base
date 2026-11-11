import unittest
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from app.hosting_history import complete_window, measurement_interval, network_rates, resource_rates
from app.test_cases.measurement_fixtures import measurement


def rate_pair(elapsed=30, wall=None):
    server = SimpleNamespace(id="server1", ipv4="213.165.93.96")
    previous = measurement(server)
    previous["observed_at"] = datetime(2026, 11, 11, 12, tzinfo=UTC).isoformat()
    current = deepcopy(previous)
    current["uptime_seconds"] += elapsed
    current["observed_at"] = (datetime.fromisoformat(previous["observed_at"]) + timedelta(seconds=elapsed if wall is None else wall)).isoformat()
    current["network"].update(rx_bytes=previous["network"]["rx_bytes"] + 3000, tx_bytes=previous["network"]["tx_bytes"] + 6000)
    cpu = current["resources"]["cpu"]
    cpu.update(total_ticks=cpu["total_ticks"] + 3000, idle_ticks=cpu["idle_ticks"] + 2400, steal_ticks=60)
    current["resources"]["network"].update(rx_errors=1, tx_dropped=2)
    return current, previous


class HostingHistoryCases(unittest.TestCase):
    def test_measurement_intervals_require_same_boot_interfaces_and_exact_monotonic_boundaries(self):
        for elapsed in [9, 10, 11, 179, 180, 181]:
            current, previous = rate_pair(elapsed)
            with self.subTest(elapsed=elapsed):
                self.assertEqual(measurement_interval(current, previous), elapsed if 10 <= elapsed <= 180 else None)
        for difference in [-6, -5, -4, 4, 5, 6]:
            current, previous = rate_pair(30, 30 + difference)
            with self.subTest(wall_difference=difference):
                self.assertEqual(measurement_interval(current, previous), 30 if abs(difference) <= 5 else None)
        current, previous = rate_pair()
        self.assertIsNone(measurement_interval(current, None))
        for changed in [{**previous, "boot_id": "own-other-boot"}, {**previous, "network": {**previous["network"], "interfaces": ["eth1"]}}]:
            with self.subTest(previous=changed["boot_id"], interfaces=changed["network"]["interfaces"]):
                self.assertIsNone(measurement_interval(current, changed))

    def test_network_rates_preserve_real_zero_and_reject_counter_reset_without_mutating_samples(self):
        current, previous = rate_pair()
        original = deepcopy((current, previous))
        self.assertEqual(network_rates(current, previous), {"rx_bytes_per_second": 100, "tx_bytes_per_second": 200})
        zero = {**current, "network": deepcopy(previous["network"])}
        self.assertEqual(network_rates(zero, previous), {"rx_bytes_per_second": 0, "tx_bytes_per_second": 0})
        for key in ["rx_bytes", "tx_bytes"]:
            changed = {**current, "network": {**current["network"], key: previous["network"][key] - 1}}
            with self.subTest(counter=key):
                self.assertIsNone(network_rates(changed, previous))
        self.assertIsNone(network_rates(current, None))
        self.assertEqual((current, previous), original)

    def test_resource_rates_reject_reset_inconsistent_cpu_and_missing_measurement_pairs(self):
        current, previous = rate_pair()
        rates = resource_rates(current, previous)
        self.assertAlmostEqual(rates["busy"], 0.2)
        self.assertAlmostEqual(rates["steal"], 0.02)
        self.assertEqual((rates["network_faults"], rates["elapsed_seconds"]), (3, 30))
        for changes in [
            {"cores": 2},
            {"total_ticks": previous["resources"]["cpu"]["total_ticks"]},
            {"idle_ticks": previous["resources"]["cpu"]["idle_ticks"] - 1},
            {"idle_ticks": current["resources"]["cpu"]["total_ticks"]},
        ]:
            changed = deepcopy(current)
            changed["resources"]["cpu"].update(changes)
            with self.subTest(cpu=changes):
                self.assertIsNone(resource_rates(changed, previous))
        changed = deepcopy(current)
        older = deepcopy(previous)
        older["resources"]["network"]["tx_errors"] = 2
        changed["resources"]["network"]["tx_errors"] = 1
        self.assertIsNone(resource_rates(changed, older))
        self.assertIsNone(resource_rates(current, {key: value for key, value in previous.items() if key != "resources"}))
        self.assertIsNone(resource_rates(current, None))

    def test_complete_resource_window_requires_duration_count_current_endpoint_and_no_gaps(self):
        now = datetime(2026, 11, 11, 12, tzinfo=UTC)
        values = {"boot_id": "own-boot", "resource_rates": {"busy": 0}, "network_rates": {"rx_bytes_per_second": 0}}
        samples = [SimpleNamespace(observed_at=now + timedelta(seconds=index * 80), value=deepcopy(values)) for index in range(10)]
        server = SimpleNamespace(measured_at=samples[-1].observed_at, measurement={"boot_id": "own-boot"})
        self.assertTrue(complete_window(server, samples))
        self.assertFalse(complete_window(server, samples[1:]))
        for seconds in [719, 720, 721]:
            changed = deepcopy(samples)
            changed[0].observed_at = changed[-1].observed_at - timedelta(seconds=seconds)
            with self.subTest(span=seconds):
                self.assertEqual(complete_window(server, changed), seconds >= 720)
        for gap in [119, 120, 121]:
            changed = deepcopy(samples)
            changed[0].observed_at = changed[1].observed_at - timedelta(seconds=gap)
            with self.subTest(gap=gap):
                self.assertEqual(complete_window(server, changed), gap <= 120)
        for changes in [{"boot_id": "other"}, {"resource_rates": None}, {"network_rates": None}]:
            changed = deepcopy(samples)
            changed[4].value.update(changes)
            with self.subTest(changes=changes):
                self.assertFalse(complete_window(server, changed))
        server.measured_at += timedelta(microseconds=1)
        self.assertFalse(complete_window(server, samples))
