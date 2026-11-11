import http.client
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.controller_test_source import controller_module
from app.test_cases.controller_values import capacity


class ControllerCapacityCases(unittest.TestCase):
    def setUp(self):
        self.module = controller_module("hosting_capacity")
        self.error = controller_module("domain_registry").DomainConfigurationError

    def test_capacity_schema_types_policy_and_artifact_boundaries(self):
        self.assertTrue(self.module.capacity_descriptor(capacity()))
        self.assertTrue(self.module.capacity_descriptor(capacity(artifact_bytes=256 * 1024 * 1024, reserved_bytes=576 * 1024 * 1024)))
        legacy = {key: value for key, value in capacity().items() if key != "policy_version"} | {"disk_limit_bytes": 2**40, "site_limit": 10000}
        self.assertTrue(self.module.capacity_descriptor(legacy))
        self.assertFalse(self.module.capacity_descriptor({**legacy, "site_limit": 10001}))
        for field in ["generation", "reservation_id", "artifact_bytes", "reserved_bytes", "server_version"]:
            for value in [None, True, 0, -1, "1", 9007199254740992]:
                with self.subTest(field=field, value=value):
                    self.assertFalse(self.module.capacity_descriptor(capacity(**{field: value})))
        for changes in [
            {"reserved_bytes": 128 * 1024 * 1024 - 1},
            {"artifact_bytes": 256 * 1024 * 1024 + 1},
            {"authorization": "A" * 64},
            {"authorization": "a" * 63},
            {"policy_version": 1},
            {"extra": 1},
        ]:
            with self.subTest(changes=changes):
                self.assertFalse(self.module.capacity_descriptor(capacity(**changes)))

    def test_storage_exact_headroom_recovery_and_activation_boundaries(self):
        mebibyte = 1024 * 1024
        for available, raw_free, recovering, allowed in [
            (640 * mebibyte, 640 * mebibyte, False, True),
            (640 * mebibyte - 1, 640 * mebibyte, False, False),
            (800 * mebibyte, 639 * mebibyte, False, False),
            (608 * mebibyte, 608 * mebibyte, True, True),
            (608 * mebibyte - 1, 608 * mebibyte, True, False),
        ]:
            filesystem = SimpleNamespace(f_blocks=2 * 1024 * mebibyte, f_frsize=1, f_bfree=raw_free, f_bavail=available)
            with self.subTest(available=available, recovering=recovering), patch.object(self.module.os, "statvfs", return_value=filesystem):
                if allowed:
                    self.module.check_storage_capacity(capacity(), "/own-unit-storage", "own-unit-site", recovering)
                else:
                    with self.assertRaises(self.error):
                        self.module.check_storage_capacity(capacity(), "/own-unit-storage", "own-unit-site", recovering)
        for free in [512 * mebibyte, 512 * mebibyte - 1]:
            filesystem = SimpleNamespace(f_blocks=2 * 1024 * mebibyte, f_frsize=1, f_bfree=free, f_bavail=free)
            with self.subTest(activation_free=free), patch.object(self.module.os, "statvfs", return_value=filesystem):
                if free == 512 * mebibyte:
                    self.module.check_activation_capacity(capacity(), "/own-unit-storage")
                else:
                    with self.assertRaises(self.error):
                        self.module.check_activation_capacity(capacity(), "/own-unit-storage")

    def test_authorization_requires_current_response_and_closes_connection(self):
        for status in [204, 200, 403, 500]:
            connection = Mock()
            connection.getresponse.return_value.status = status
            with self.subTest(status=status), patch.object(self.module.http.client, "HTTPSConnection", return_value=connection) as transport:
                if status == 204:
                    self.module.verify_authorization(capacity(), "b" * 64)
                else:
                    with self.assertRaises(self.error):
                        self.module.verify_authorization(capacity(), "b" * 64)
                transport.assert_called_once_with("kunden.bievjucs-websites.de", timeout=15)
                self.assertIn("proof=" + "a" * 64 + "&record_sha256=" + "b" * 64, connection.request.call_args.args[1])
                connection.close.assert_called_once()
        for error in [OSError("Own transport error"), http.client.HTTPException("Own protocol error")]:
            connection = Mock()
            connection.request.side_effect = error
            with self.subTest(error=type(error).__name__), patch.object(self.module.http.client, "HTTPSConnection", return_value=connection):
                with self.assertRaises(self.error):
                    self.module.verify_authorization(capacity(), "b" * 64)
                connection.close.assert_called_once()
