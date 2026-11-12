import unittest
from copy import deepcopy

from flask import Flask

from app.e2e_versions import backend_versions, recorded_versions, valid_release, validate_browser_versions


class E2EVersionCases(unittest.TestCase):
    def test_software_release_requires_full_lowercase_commit_or_explicit_local_without_trailing_data(self):
        accepted = ["a" * 40, "0" * 40, "0123456789abcdef" * 2 + "01234567", "local"]
        rejected = [None, True, 1, [], {}, "", "a" * 39, "a" * 41, "A" * 40, "g" * 40, " local", "local\n", "a" * 40 + "\n"]
        for value in accepted + rejected:
            with self.subTest(value=value):
                self.assertEqual(valid_release(value), value in accepted)

    def test_backend_version_snapshot_preserves_previous_release_and_never_mutates_or_invents_unknown_versions(self):
        application = Flask(__name__)
        previous = ["a" * 40]
        with application.app_context():
            for release in [None, "invalid", "a" * 40, "b" * 40, "local"]:
                with self.subTest(release=release):
                    application.config["DASHBOARD_RELEASE"] = release
                    expected = [*previous, release] if release in ["b" * 40, "local"] else previous
                    result = backend_versions(previous)
                    self.assertEqual(result, expected)
                    self.assertIsNot(result, previous)
                    self.assertEqual(previous, ["a" * 40])
            for invalid in [None, "a" * 40, [None], [True], ["a" * 40, "a" * 40], [{}]]:
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    backend_versions(invalid)

    def test_browser_software_versions_validate_exact_fields_components_values_and_unique_pairs(self):
        entry = {"component": "browser", "release": "a" * 40}
        variants = [None, "versions", {}, [None], [[]], [{}], [{**entry, "extra": True}], [entry, entry]]
        variants.extend([{**entry, "component": value}] for value in [None, True, [], "backend", "website", "browser\n"])
        variants.extend([{**entry, "release": value}] for value in [None, 1, {}, "a" * 39, "a" * 41, "local\n"])
        for value in variants:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_browser_versions(value)
        for component in ["browser", "admin", "freelancer", "portal"]:
            with self.subTest(component=component):
                entries = [{**entry, "component": component}, {"component": component, "release": "local"}]
                self.assertIs(validate_browser_versions(entries), entries)

    def test_browser_version_count_has_exact_thirty_two_limit_with_neighboring_counts(self):
        for count in [0, 31, 32, 33]:
            with self.subTest(count=count):
                value = [{"component": "browser", "release": f"{number:040x}"} for number in range(count)]
                if count <= 32:
                    self.assertIs(validate_browser_versions(value), value)
                else:
                    with self.assertRaises(ValueError):
                        validate_browser_versions(value)

    def test_recorded_version_read_is_stored_evidence_only_with_stable_order_without_current_config_retrofit(self):
        application = Flask(__name__)
        application.config["DASHBOARD_RELEASE"] = "f" * 40
        backend = ["a" * 40, "a" * 40, None, {}, "local"]
        entry = {"component": "admin", "release": "b" * 40}
        browser = [None, {}, [entry], [entry], [{"component": "backend", "release": "f" * 40}]]
        original = deepcopy((backend, browser))
        with application.app_context():
            self.assertEqual(recorded_versions(None, []), [])
            result = recorded_versions(backend, browser)
        self.assertEqual(result, [{"component": "backend", "release": "a" * 40}, {"component": "backend", "release": "local"}, entry])
        self.assertNotIn("f" * 40, str(result))
        self.assertEqual((backend, browser), original)
