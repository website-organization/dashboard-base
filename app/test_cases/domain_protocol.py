import unittest
from copy import deepcopy
from unittest.mock import patch

from flask import Flask, session
from itsdangerous import URLSafeTimedSerializer
from werkzeug.exceptions import Forbidden

from app.domain_records import valid_domain_artifact, valid_domain_record
from app.domain_tokens import domain_form_token, verify_domain_form
from app.hosting_record import valid_hosting_capacity


def protocol_record():
    capacity = {
        "generation": 1,
        "reservation_id": 1,
        "artifact_bytes": 1024,
        "reserved_bytes": 64 * 1024 * 1024 + 2048,
        "server_version": 1,
        "policy_version": 2,
        "authorization": "a" * 64,
    }
    artifact = {"slug": "own-site", "commit": "b" * 40, "sequence": 1, "source_tree": "c" * 40, "archive_sha256": "d" * 64}
    return {
        "version": 3,
        "generation": 1,
        "hostname": "own.example.org",
        "enabled": True,
        "server_id": "server1",
        "capacity": capacity,
        "artifact": artifact,
    }


class DomainProtocolCases(unittest.TestCase):
    def test_domain_record_types_versions_and_exact_fields_fail_closed(self):
        record = protocol_record()
        self.assertTrue(valid_domain_record(record))
        for value in [None, [], "record", 1, True]:
            with self.subTest(container=value):
                self.assertFalse(valid_domain_record(value))
        for version in [None, [], {}, True, "3", 0, 4]:
            with self.subTest(version=version):
                self.assertFalse(valid_domain_record({**record, "version": version}))
        for key in record:
            with self.subTest(missing=key):
                self.assertFalse(valid_domain_record({field: value for field, value in record.items() if field != key}))
        self.assertFalse(valid_domain_record({**record, "extra": True}))

    def test_domain_generation_hostname_and_enabled_boundaries(self):
        record = protocol_record()
        for value, expected in [(0, False), (1, True), (2**63 - 1, True), (2**63, False), (True, False), ("1", False), (1.0, False)]:
            candidate = {**record, "generation": value, "enabled": False, "capacity": None, "artifact": None}
            with self.subTest(generation=value):
                self.assertEqual(valid_domain_record(candidate), expected)
        for hostname in ["EXAMPLE.org", "own.example.org.", "127.0.0.1", "localhost", "bievjucs-websites.de", [], None]:
            with self.subTest(hostname=hostname):
                self.assertFalse(valid_domain_record({**record, "hostname": hostname}))
        for enabled in [None, "true", 1, 0, []]:
            with self.subTest(enabled=enabled):
                self.assertFalse(valid_domain_record({**record, "enabled": enabled}))

    def test_artifact_identity_types_and_sequence_boundaries(self):
        artifact = protocol_record()["artifact"]
        for value in [None, [], "artifact", {}]:
            with self.subTest(container=value):
                self.assertFalse(valid_domain_artifact(value))
        for changes in [
            {"slug": "../foreign"},
            {"slug": "a" * 81},
            {"slug": 1},
            {"commit": "A" * 40},
            {"source_tree": "a" * 39},
            {"archive_sha256": "a" * 63},
            {"sequence": True},
            {"sequence": -1},
            {"sequence": 10**12},
            {"extra": 1},
        ]:
            with self.subTest(changes=changes):
                self.assertFalse(valid_domain_artifact({**artifact, **changes}))
        for sequence in [0, 1, 999999999999]:
            with self.subTest(sequence=sequence):
                self.assertTrue(valid_domain_artifact({**artifact, "sequence": sequence}))

    def test_disabled_routes_and_legacy_are_explicit_and_immutable(self):
        active = protocol_record()
        disabled = {**active, "enabled": False, "capacity": None, "artifact": None}
        original = deepcopy(disabled)
        self.assertTrue(valid_domain_record(disabled))
        self.assertFalse(valid_domain_record({**disabled, "artifact": active["artifact"]}))
        self.assertFalse(valid_domain_record({**disabled, "capacity": active["capacity"]}))
        legacy = {key: value for key, value in active.items() if key not in {"server_id", "capacity"}}
        legacy["version"] = 2
        self.assertFalse(valid_domain_record(legacy))
        self.assertTrue(valid_domain_record(legacy, legacy=True))
        self.assertEqual(disabled, original)

    def test_capacity_policy_size_and_integer_limits(self):
        capacity = protocol_record()["capacity"]
        for changes in [
            {"policy_version": True},
            {"policy_version": 1},
            {"artifact_bytes": 0},
            {"artifact_bytes": 256 * 1024 * 1024 + 1},
            {"reserved_bytes": capacity["reserved_bytes"] - 1},
            {"server_version": True},
            {"reservation_id": 2**53},
            {"authorization": "A" * 64},
            {"authorization": None},
            {"extra": 1},
        ]:
            with self.subTest(changes=changes):
                self.assertFalse(valid_hosting_capacity({**capacity, **changes}))
        for size in [1, 256 * 1024 * 1024 - 1, 256 * 1024 * 1024]:
            with self.subTest(size=size):
                self.assertTrue(valid_hosting_capacity({**capacity, "artifact_bytes": size, "reserved_bytes": 2 * size + 64 * 1024 * 1024}))

    def test_domain_form_confirmation_binds_customer_session_version_and_age(self):
        application = Flask(__name__)
        application.secret_key = "own-isolated-domain-token-key"
        with application.test_request_context("/"):
            token = domain_form_token("own-customer", 1)
            value = {"confirmation_token": token, "version": 1}
            self.assertIsNone(verify_domain_form("own-customer", value))
            for changes in [{"version": True}, {"version": 2}, {"version": -1}, {"confirmation_token": "bad"}, {"confirmation_token": "a" * 2001}]:
                with self.subTest(changes=changes), self.assertRaises(Forbidden):
                    verify_domain_form("own-customer", {**value, **changes})
            with self.assertRaises(Forbidden):
                verify_domain_form("other-customer", value)
            nonce = session["customer_domain_nonce"]
            session["customer_domain_nonce"] = "changed-session"
            with self.assertRaises(Forbidden):
                verify_domain_form("own-customer", value)
            session["customer_domain_nonce"] = nonce
            with patch("itsdangerous.timed.time.time", return_value=1000):
                expired = domain_form_token("own-customer", 1)
            for now in [2799, 2800]:
                with self.subTest(age=now - 1000), patch("itsdangerous.timed.time.time", return_value=now):
                    self.assertIsNone(verify_domain_form("own-customer", {**value, "confirmation_token": expired}))
            with patch("itsdangerous.timed.time.time", return_value=2801), self.assertRaises(Forbidden):
                verify_domain_form("own-customer", {**value, "confirmation_token": expired})
            malformed = URLSafeTimedSerializer(application.secret_key, salt="customer-domain-v1").dumps(["wrong-container"])
            with self.assertRaises(Forbidden):
                verify_domain_form("own-customer", {**value, "confirmation_token": malformed})
