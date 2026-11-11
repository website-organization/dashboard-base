import hashlib
from copy import deepcopy
from unittest.mock import patch

from app.domain_probe import probe_domain, valid_domain_probe
from app.website_publication import PublicationUnavailable
from integration.domain_probe_fixtures import DomainProbeCase


class ActualDomainProbeHealthCases(DomainProbeCase):
    def setUp(self):
        super().setUp()
        selected = self.selected
        self.index = self.production / selected.customer.slug / "releases" / selected.preview.release.name / "index.html"
        self.response = {"release": selected.preview.release.name, "content_sha256": hashlib.sha256(self.index.read_bytes()).hexdigest()}
        self.result = {"status": "PASSED", "failures": [], "responses": {"https": self.response}}

    def test_actual_domain_probe_hashes_assigned_release_and_issues_valid_short_lived_authorization_for_correct_access_mode(self):
        selected = self.selected
        before = deepcopy(selected.domain.publish_request)
        for live, anonymous_status in [(False, 403), (True, 200)]:
            selected.customer.live = live
            with self.subTest(live=live), patch("app.domain_probe.collect_site_health", return_value=deepcopy(self.result)) as boundary:
                self.assertEqual(probe_domain(selected.customer, selected.domain)["status"], "PASSED")
                self.assertEqual(boundary.call_args.args[0], "https://" + selected.domain.hostname)
                self.assertEqual(boundary.call_args.kwargs, {"anonymous_status": anonymous_status})
                authorization = boundary.call_args.args[1]
                self.assertEqual(valid_domain_probe(selected.customer, selected.domain, authorization), selected.preview.publication)
        self.assertEqual(selected.domain.publish_request, before)

    def test_actual_domain_probe_requires_both_exact_release_and_index_bytes_and_keeps_access_failure_distinct(self):
        selected = self.selected
        for response, failures, expected in [
            ({**self.response, "release": "foreign-release"}, [], ["DOMAIN_ROUTE_MISMATCH"]),
            ({**self.response, "content_sha256": "f" * 64}, [], ["DOMAIN_ROUTE_MISMATCH"]),
            (self.response, ["PREVIEW_AUTH_FAILED"], ["DOMAIN_ACCESS_MISMATCH"]),
            ({}, ["CHECK_UNAVAILABLE"], ["CHECK_UNAVAILABLE", "DOMAIN_ROUTE_MISMATCH"]),
            ({}, ["HTTPS_CONTENT_FAILED", "PREVIEW_AUTH_FAILED"], ["HTTPS_CONTENT_FAILED", "DOMAIN_ACCESS_MISMATCH", "DOMAIN_ROUTE_MISMATCH"]),
        ]:
            result = {"status": "FAILED" if failures else "PASSED", "failures": failures, "responses": {"https": response}}
            with self.subTest(failures=expected), patch("app.domain_probe.collect_site_health", return_value=result):
                checked = probe_domain(selected.customer, selected.domain)
                self.assertEqual((checked["status"], checked["failures"]), ("FAILED", expected))

    def test_actual_domain_probe_rejects_missing_or_linked_index_before_external_health_request(self):
        selected = self.selected
        content = self.index.read_bytes()
        foreign = self.directory / "own-protected-file"
        foreign.write_bytes(b"Own protected content")
        self.index.unlink()
        with patch("app.domain_probe.collect_site_health") as boundary:
            with self.assertRaises(PublicationUnavailable):
                probe_domain(selected.customer, selected.domain)
            self.index.symlink_to(foreign)
            with self.assertRaises(PublicationUnavailable):
                probe_domain(selected.customer, selected.domain)
            boundary.assert_not_called()
        self.assertEqual(foreign.read_bytes(), b"Own protected content")
        self.index.unlink()
        self.index.write_bytes(content)
