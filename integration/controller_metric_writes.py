import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.controller_test_source import controller_module


class ActualControllerMetricWriteCases(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="own-controller-metric-write-")))
        self.module = controller_module("hosting_metrics")
        self.destination = self.root / "measurement.json"
        self.module.write_metrics(self.destination, {"own": "previous"})
        self.original = self.destination.read_bytes()

    def test_atomic_measurement_exact_size_limit_and_adjacent_bytes(self):
        overhead = len((json.dumps({"payload": ""}, sort_keys=True) + "\n").encode())
        for difference in [-1, 0, 1]:
            with self.subTest(bytes_from_limit=difference):
                value = {"payload": "x" * (4 * 1024 * 1024 - overhead + difference)}
                previous = self.destination.read_bytes()
                if difference > 0:
                    with self.assertRaisesRegex(ValueError, "Größe"):
                        self.module.write_metrics(self.destination, value)
                    self.assertEqual(self.destination.read_bytes(), previous)
                else:
                    self.module.write_metrics(self.destination, value)
                    self.assertEqual(self.destination.stat().st_size, 4 * 1024 * 1024 + difference)
                    self.assertEqual(json.loads(self.destination.read_text()), value)
                    self.assertEqual(self.destination.stat().st_mode & 0o777, 0o644)
                self.assertEqual(list(self.root.glob(".hosting-metrics-*")), [])

    def test_untrusted_directory_owner_links_and_failed_replace_preserve_old_measurement(self):
        uid = os.geteuid()
        with patch.object(self.module.os, "geteuid", return_value=uid + 1), self.assertRaisesRegex(ValueError, "geschütztes"):
            self.module.write_metrics(self.destination, {"own": "forbidden"})
        self.root.chmod(0o777)
        try:
            with self.assertRaisesRegex(ValueError, "geschütztes"):
                self.module.write_metrics(self.destination, {"own": "forbidden"})
        finally:
            self.root.chmod(0o700)
        linked_parent = self.root / "linked-parent"
        linked_parent.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "geschütztes"):
            self.module.write_metrics(linked_parent / "measurement.json", {"own": "forbidden"})
        linked_file = self.root / "linked.json"
        linked_file.symlink_to(self.destination)
        with self.assertRaisesRegex(ValueError, "geschütztes"):
            self.module.write_metrics(linked_file, {"own": "forbidden"})
        native_replace = self.module.os.replace

        def failed_replace(source, destination):
            self.assertEqual(Path(source).parent, self.root)
            self.assertEqual(Path(destination), self.destination)
            self.assertEqual(Path(source).stat().st_mode & 0o777, 0o644)
            self.assertEqual(json.loads(Path(source).read_text()), {"own": "next"})
            raise OSError("Own replacement failure")

        with patch.object(self.module.os, "replace", side_effect=failed_replace), self.assertRaisesRegex(OSError, "Own replacement"):
            self.module.write_metrics(self.destination, {"own": "next"})
        self.assertEqual(self.destination.read_bytes(), self.original)
        self.assertEqual(list(self.root.glob(".hosting-metrics-*")), [])
        self.assertEqual(self.module.os.replace, native_replace)
        self.module.write_metrics(self.destination, {"own": "retry"})
        self.assertEqual(json.loads(self.destination.read_text()), {"own": "retry"})
