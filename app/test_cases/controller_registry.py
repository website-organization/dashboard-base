import json
import unittest
from copy import deepcopy

from app.controller_test_source import controller_module
from app.test_cases.controller_values import artifact, capacity, domain_record, registry_entry


class ControllerRegistryCases(unittest.TestCase):
    def setUp(self):
        self.registry = controller_module("domain_registry")
        self.error = self.registry.DomainConfigurationError

    def test_registry_versions_and_inactive_routes(self):
        for version in [1, 2, 3]:
            for enabled in [True, False]:
                with self.subTest(version=version, enabled=enabled):
                    record = {"version": version, "generation": 1, "hostname": "own-unit-shop.example.org", "enabled": enabled}
                    if version >= 2:
                        record["artifact"] = artifact() if enabled else None
                    if version == 3:
                        record.update(server_id="server1", capacity=capacity() if enabled else None)
                    original = deepcopy(record)
                    self.assertEqual(self.registry.parse_registry([registry_entry(record)]), {"a" * 64: original})
                    self.assertEqual(record, original)

    def test_registry_rejects_invalid_types_and_publication_bindings(self):
        for changes in [
            {"version": []},
            {"version": {}},
            {"version": True},
            {"version": 4},
            {"generation": True},
            {"generation": 0},
            {"generation": 9223372036854775808},
            {"enabled": 1},
            {"hostname": None},
            {"server_id": "server0"},
            {"server_id": "server01"},
            {"server_id": "server" + "1" * 27},
            {"capacity": capacity(generation=2)},
            {"artifact": None},
            {"enabled": False},
            {"unexpected": True},
        ]:
            with self.subTest(changes=changes), self.assertRaises(self.error):
                self.registry.parse_registry([registry_entry(domain_record(**changes))])
        for value in [None, [], 1, "record"]:
            with self.subTest(value=value), self.assertRaises(self.error):
                self.registry.parse_registry([registry_entry(value)])

    def test_registry_paths_modes_json_and_exact_size_limit(self):
        path, mode, content = registry_entry(domain_record())
        padded = content + b" " * (4096 - len(content))
        self.assertEqual(len(self.registry.parse_registry([(path, mode, padded)])), 1)
        for entry in [
            (path, mode, padded + b" "),
            (path, "100755", content),
            (path, "120000", content),
            ("../" + path, mode, content),
            (path.upper(), mode, content),
            (path, mode, b"{broken"),
            (path, mode, b'{"version":1,"version":2}'),
            (path, mode, b"\xff"),
        ]:
            with self.subTest(entry=entry[:2]), self.assertRaises(self.error):
                self.registry.parse_registry([entry])

    def test_registry_duplicate_host_owner_and_ingress_name(self):
        record = domain_record()
        first = registry_entry(record)
        for second in [registry_entry(record), registry_entry(record, "b" * 64), registry_entry(record, "a" * 40 + "b" * 24)]:
            with self.subTest(owner=second[0]), self.assertRaises(self.error):
                self.registry.parse_registry([first, second])
        inactive = domain_record(enabled=False, artifact=None, capacity=None)
        self.assertEqual(len(self.registry.parse_registry([registry_entry(inactive), registry_entry(inactive, "b" * 64)])), 2)

    def test_public_hostname_and_preview_domains_remain_separate(self):
        for hostname in ["example.org", "xn--bcher-kva.de", "a" * 63 + ".de"] + [
            f"live-target-mock-site-{number}.bievjucs-websites.de" for number in ("01", "02", "03")
        ]:
            with self.subTest(hostname=hostname):
                self.assertTrue(self.registry.valid_hostname(hostname))
        for hostname in [
            None,
            "EXAMPLE.org",
            "localhost",
            "127.0.0.1",
            "https://example.org",
            "bad_.org",
            "-bad.org",
            "bad-.org",
            "a" * 64 + ".de",
            "bievjucs-websites.de",
            "live-target-mock-site-04.bievjucs-websites.de",
            "vorschau.own-site.bievjucs-websites.de",
            "x.local",
            "x.onion",
        ]:
            with self.subTest(hostname=hostname):
                self.assertFalse(self.registry.valid_hostname(hostname))

    def test_record_digest_is_canonical_and_binds_every_field(self):
        record = domain_record()
        digest = self.registry.record_digest(record)
        self.assertEqual(len(digest), 64)
        self.assertEqual(self.registry.record_digest(dict(reversed(list(record.items())))), digest)
        for field, value in [("generation", 2), ("hostname", "other.example.org"), ("server_id", "server2"), ("enabled", False)]:
            with self.subTest(field=field):
                self.assertNotEqual(self.registry.record_digest({**record, field: value}), digest)
        ingress = self.registry.domain_ingress("a" * 64, record)
        self.assertEqual(ingress["spec"]["rules"][0]["host"], record["hostname"])
        self.assertEqual(ingress["metadata"]["annotations"]["website-project.io/record-sha256"], digest)
        self.assertEqual(json.loads(self.registry.canonical_record(record)), record)
