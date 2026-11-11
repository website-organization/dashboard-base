import threading
import unittest
from copy import deepcopy
from datetime import UTC, datetime
from unittest.mock import Mock, call, patch

import dns.exception
import dns.resolver
import dns.rrset

from app.domain_dns import inspect_domain_dns, lookup_domain


class DomainDnsCases(unittest.TestCase):
    def setUp(self):
        self.host, self.token = "own-domain.example.org", "own-token"
        self.resolvers = ["1.1.1.1", "8.8.8.8"]
        self.answers = {
            "A": dns.rrset.from_text(self.host, 30, "IN", "A", "213.165.93.96", "213.165.93.95"),
            "AAAA": dns.rrset.from_text(self.host, 30, "IN", "AAAA", "2606:4700:4700::1111"),
            "TXT": dns.rrset.from_text(self.host, 30, "IN", "TXT", '"unrelated"', '"website-project=" "own-token"'),
        }
        self.resolver = Mock()

        def resolve(name, kind, **options):
            answer = self.answers[kind]
            if isinstance(answer, Exception):
                raise answer
            return answer

        self.resolver.resolve.side_effect = resolve
        self.construct = self.enterContext(patch("app.domain_dns.dns.resolver.Resolver", return_value=self.resolver))
        self.good = {"A": ["213.165.93.96"], "AAAA": [], "verification_found": True}

    def test_dns_lookup_reads_fully_qualified_records_and_joins_only_matching_txt_chunks(self):
        result = lookup_domain(self.host, self.token, self.resolvers[0], port=1053)
        self.assertEqual(
            result,
            {
                "resolver": self.resolvers[0],
                "available": True,
                "records": {
                    "A": ["213.165.93.95", "213.165.93.96"],
                    "AAAA": ["2606:4700:4700::1111"],
                    "verification_found": True,
                },
            },
        )
        self.construct.assert_called_once_with(configure=False)
        self.assertEqual((self.resolver.nameservers, self.resolver.port, self.resolver.timeout, self.resolver.lifetime), (["1.1.1.1"], 1053, 1.5, 3))
        self.assertEqual(
            self.resolver.resolve.call_args_list,
            [
                call(self.host + ".", "A", search=False),
                call(self.host + ".", "AAAA", search=False),
                call("_website-verification." + self.host + ".", "TXT", search=False),
            ],
        )

    def test_dns_lookup_distinguishes_absent_records_from_resolver_failure(self):
        original = deepcopy(self.answers)
        for kind in ["A", "AAAA", "TXT"]:
            for error in [dns.resolver.NXDOMAIN(), dns.resolver.NoAnswer()]:
                self.answers = {**original, kind: error}
                with self.subTest(kind=kind, error=type(error).__name__):
                    result = lookup_domain(self.host, self.token, self.resolvers[0])
                    self.assertTrue(result["available"])
                    self.assertEqual(result["records"]["verification_found" if kind == "TXT" else kind], False if kind == "TXT" else [])

    def test_dns_lookup_rejects_partial_answers_after_timeout_transport_or_invalid_response(self):
        original = deepcopy(self.answers)
        for kind in ["A", "AAAA", "TXT"]:
            for error in [dns.exception.Timeout(), dns.resolver.NoNameservers(), OSError("own"), ValueError("own")]:
                self.answers = {**original, kind: error}
                with self.subTest(kind=kind, error=type(error).__name__):
                    self.assertEqual(
                        lookup_domain(self.host, self.token, self.resolvers[0]), {"resolver": self.resolvers[0], "available": False, "records": {}}
                    )

    def test_dns_inspection_uses_two_actual_threads_and_requires_complete_allowed_targets_and_owner(self):
        barrier, identifiers = threading.Barrier(2, timeout=5), set()
        self.good["AAAA"] = ["2606:4700:4700::1111"]

        def boundary(host, token, server, port):
            self.assertEqual((host, token, port), (self.host, self.token, 1053))
            identifiers.add(threading.get_ident())
            barrier.wait()
            return {"resolver": server, "available": True, "records": deepcopy(self.good)}

        before = datetime.now(UTC)
        with patch("app.domain_dns.lookup_domain", side_effect=boundary):
            result = inspect_domain_dns(
                self.host, self.token, ["213.165.93.96", "213.165.93.95"], ["2606:4700:4700:0000:0000:0000:0000:1111"], self.resolvers, port=1053
            )
        self.assertEqual((result["status"], result["failures"]), ("PASSED", []))
        self.assertEqual([check["resolver"] for check in result["checks"]], self.resolvers)
        self.assertEqual(len(identifiers), 2)
        self.assertNotIn(threading.get_ident(), identifiers)
        self.assertLessEqual(before, datetime.fromisoformat(result["checked_at"]))
        self.assertLessEqual(datetime.fromisoformat(result["checked_at"]), datetime.now(UTC))

    def test_dns_inspection_keeps_unavailable_wrong_addresses_and_missing_owner_as_distinct_failures(self):
        for records, available, expected in [
            (self.good, False, ["DNS_UNAVAILABLE"]),
            ({**self.good, "A": []}, True, ["IPV4_MISMATCH"]),
            ({**self.good, "A": ["213.165.93.96", "213.165.93.94"]}, True, ["IPV4_MISMATCH"]),
            ({**self.good, "AAAA": ["2606:4700:4700::1111"]}, True, ["IPV6_MISMATCH"]),
            ({**self.good, "verification_found": False}, True, ["OWNERSHIP_MISSING"]),
            ({"A": [], "AAAA": ["2606:4700:4700::1111"], "verification_found": False}, True, ["IPV4_MISMATCH", "IPV6_MISMATCH", "OWNERSHIP_MISSING"]),
        ]:

            def boundary(host, token, server, port, available=available, records=records):
                return {
                    "resolver": server,
                    "available": available if server == self.resolvers[1] else True,
                    "records": records if server == self.resolvers[1] else self.good,
                }

            with self.subTest(expected=expected), patch("app.domain_dns.lookup_domain", side_effect=boundary):
                result = inspect_domain_dns(self.host, self.token, ["213.165.93.96"], [], self.resolvers)
                self.assertEqual((result["status"], result["failures"]), ("FAILED", expected))

    def test_dns_inspection_rejects_invalid_configuration_before_any_resolver_operation(self):
        for ipv4, ipv6, resolvers in [
            ([], [], self.resolvers),
            (["bad"], [], self.resolvers),
            (["127.0.0.1"], [], self.resolvers),
            (["2606:4700:4700::1111"], [], self.resolvers),
            (["213.165.93.96"], ["::1"], self.resolvers),
            (["213.165.93.96"], ["213.165.93.95"], self.resolvers),
            *[(["213.165.93.96"], [], value) for value in [[], ["1.1.1.1"], self.resolvers + ["9.9.9.9"], ["1.1.1.1"] * 2]],
        ]:
            with self.subTest(ipv4=ipv4, ipv6=ipv6, resolvers=resolvers), patch("app.domain_dns.lookup_domain") as boundary:
                with self.assertRaises(ValueError):
                    inspect_domain_dns(self.host, self.token, ipv4, ipv6, resolvers)
                boundary.assert_not_called()
