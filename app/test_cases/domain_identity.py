import unittest
from types import SimpleNamespace

from app.customer_identity import valid_customer_code
from app.domain_names import domain_hostname
from app.portal_acceptance_state import acceptance_digest, valid_acceptance
from app.preview_requirements import matches_publication, required_build_checks


class DomainIdentityCases(unittest.TestCase):
    def test_customer_code_character_classes(self):
        for value in ["abcdefghij", "ABCDEFGHIJ", "0123456789", "_-aBcD0123"]:
            with self.subTest(value=value):
                self.assertTrue(valid_customer_code(value))
        for value in ["äbcdefghij", "abcdefghi ", "abcdefghi/", "abcdefghi\x00", "abcdefghi\n"]:
            with self.subTest(value=value):
                self.assertFalse(valid_customer_code(value))

    def test_public_domain_normalization(self):
        for value, expected in [("Example.COM", "example.com"), ("example.com.", "example.com"), ("bücher.de", "xn--bcher-kva.de")]:
            with self.subTest(value=value):
                self.assertEqual(domain_hostname(value), expected)

    def test_domain_internal_url_ip_and_size_rejected(self):
        for value in [
            None,
            "",
            1,
            " example.com",
            "example.com ",
            "https://example.com",
            "example.com/x",
            "127.0.0.1",
            "[::1]",
            "a.localhost",
            "a.local",
            "a.internal",
            "a.invalid",
            "a.test",
            "a.example",
            "a.onion",
            "a.123",
            "bievjucs-websites.de",
            "kunden.bievjucs-websites.de",
            "vorschau.own.bievjucs-websites.de",
            "a" * 64 + ".com",
            "a..com",
            "-a.com",
            "a-.com",
            "a_b.com",
            "example.com\n",
        ]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                domain_hostname(value)

    def test_acceptance_digest_binds_every_identity(self):
        publication = {"slug": "own", "commit": "a" * 40, "sequence": 1}
        artifact = {"sha256": "b" * 64, "bytes": 123}
        digest = acceptance_digest("own-customer", 1, publication, artifact)
        record = SimpleNamespace(customer_id="own-customer", build_id=1, publication=publication, artifact=artifact, content_sha256=digest)
        self.assertTrue(valid_acceptance(record))
        self.assertEqual(digest, acceptance_digest("own-customer", 1, dict(reversed(list(publication.items()))), artifact))
        for changes in [
            {"customer_id": "other"},
            {"build_id": 2},
            {"publication": {**publication, "sequence": 2}},
            {"artifact": {**artifact, "bytes": 124}},
            {"content_sha256": "0" * 64},
            {"publication": None},
            {"artifact": []},
        ]:
            with self.subTest(changes=changes):
                self.assertFalse(valid_acceptance(SimpleNamespace(**{**vars(record), **changes})))
        self.assertFalse(valid_acceptance(None))

    def test_build_checks_distinguish_initial_and_update(self):
        initial = required_build_checks(SimpleNamespace(update_request_id=None))
        update = required_build_checks(SimpleNamespace(update_request_id=1))
        self.assertTrue({"original_text", "original_links", "original_forms"} <= initial)
        self.assertFalse({"original_text", "original_links", "original_forms"} & update)
        self.assertTrue({"update_scope", "local_links", "existing_forms", "lint", "viewport", "media"} <= update)

    def test_publication_matching_prefers_source_tree(self):
        build = SimpleNamespace(review={"source_tree": "a" * 40}, commit_sha="b" * 40)
        for publication, expected in [
            (None, False),
            ({"source_tree": "a" * 40, "commit": "c" * 40}, True),
            ({"source_tree": "d" * 40, "commit": "b" * 40}, False),
            ({"commit": "b" * 40}, True),
            ({"commit": "c" * 40}, False),
        ]:
            with self.subTest(publication=publication):
                self.assertEqual(matches_publication(build, publication), expected)
