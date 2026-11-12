import json
from pathlib import Path
from unittest.mock import patch

from integration.controller_process_fixtures import ControllerProcessCase


class ActualControllerTransferCases(ControllerProcessCase):
    def test_cached_active_package_requires_new_authorization_for_missing_route_or_changed_record(self):
        self.responses.extend([204, 204])
        self.assert_active()
        for change in ["missing-route", "new-generation"]:
            with self.subTest(change=change):
                if change == "missing-route":
                    self.route.write_text("{}\n")
                else:
                    self.record = {**self.record, "generation": 2, "capacity": {**self.record["capacity"], "generation": 2}}
                route_bytes = self.route.read_bytes()
                status_bytes = (self.status / ("a" * 64 + ".json")).read_bytes()
                self.responses.append(403)
                with self.assertRaisesRegex(self.error, "nicht mehr aktuell"):
                    self.reconcile()
                self.assertEqual(self.route.read_bytes(), route_bytes)
                self.assertEqual((self.status / ("a" * 64 + ".json")).read_bytes(), status_bytes)
                self.assertEqual(len(self.transfers), 1)
                self.responses.append(204)
                self.assert_active()
        self.assertEqual((len(self.requests), len(self.transfers)), (6, 1))

    def test_cached_package_after_failed_route_write_cannot_bypass_revoked_reservation_on_retry(self):
        native_replace = self.transfer.os.replace

        def fail_route(source, destination):
            if Path(destination) == self.route:
                raise OSError("Own route replacement failure")
            return native_replace(source, destination)

        self.responses.extend([204, 204])
        with patch.object(self.transfer.os, "replace", side_effect=fail_route), self.assertRaisesRegex(OSError, "Own route"):
            self.reconcile()
        self.assertTrue(self.release().is_dir())
        self.assertEqual(len(list((self.state / "artifacts").glob("own-unit-site-*.json"))), 1)
        self.assert_no_activation()
        original = self.transfer.tree_manifest(self.release())
        self.responses.append(403)
        with self.assertRaisesRegex(self.error, "nicht mehr aktuell"):
            self.reconcile()
        self.assertEqual((len(self.requests), len(self.transfers)), (3, 1))
        self.assert_no_activation()
        self.assertEqual(self.transfer.tree_manifest(self.release()), original)
        self.responses.append(204)
        self.assert_active()
        self.assertEqual((len(self.requests), len(self.transfers)), (4, 1))

    def test_revoked_reservation_after_real_transfer_never_activates_and_authorized_retry_succeeds(self):
        self.responses.extend([204, 403])
        with self.assertRaisesRegex(self.error, "nicht mehr aktuell"):
            self.reconcile()
        self.assertEqual((len(self.requests), len(self.transfers)), (2, 1))
        self.assertFalse(self.release().exists())
        self.assert_no_activation()
        self.assertEqual(list((self.state / "artifacts").iterdir()), [])
        self.responses.extend([204, 204])
        self.assert_active()
        self.assertEqual((len(self.requests), len(self.transfers)), (4, 2))
        digest = self.routes.record_digest(self.record)
        expected = "/api/hosting-reservations/1/authorize?proof=" + "a" * 64 + "&record_sha256=" + digest
        self.assertEqual(self.requests, [expected] * 4)
        self.assertEqual(list((self.storage / ".incoming").iterdir()), [])

    def test_actual_failed_transfer_preserves_routes_and_retry_installs_complete_version(self):
        held = self.archive.with_suffix(".held")
        self.archive.rename(held)
        self.responses.append(204)
        with self.assertRaisesRegex(self.error, "SFTP"):
            self.reconcile()
        self.assertEqual((len(self.requests), len(self.transfers)), (1, 1))
        self.assertFalse(self.release().exists())
        self.assert_no_activation()
        held.rename(self.archive)
        self.responses.extend([204, 204])
        self.assert_active()

    def test_manifest_write_failure_keeps_route_closed_and_recovers_exact_prepared_release(self):
        native_replace = self.transfer.os.replace

        def fail_manifest(source, destination):
            if Path(destination).parent == self.state / "artifacts":
                raise OSError("Own manifest replacement failure")
            return native_replace(source, destination)

        self.responses.extend([204, 204])
        with patch.object(self.transfer.os, "replace", side_effect=fail_manifest), self.assertRaisesRegex(OSError, "Own manifest"):
            self.reconcile()
        self.assertTrue(self.release().is_dir())
        original = self.transfer.tree_manifest(self.release())
        self.assert_no_activation()
        self.responses.extend([204, 204])
        self.assert_active()
        self.assertEqual(self.transfer.tree_manifest(self.release()), original)
        self.assertEqual((len(self.requests), len(self.transfers)), (4, 2))
        manifest = next((self.state / "artifacts").glob("own-unit-site-*.json"))
        self.assertEqual(manifest.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(manifest.read_text())["files"], original)
        previous = self.route.stat().st_mtime_ns
        self.assert_active()
        self.assertEqual((len(self.requests), len(self.transfers), self.route.stat().st_mtime_ns), (4, 2, previous))
        self.assertEqual(list((self.state / "artifacts").glob(".next-*")), [])
