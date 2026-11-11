import json
import os

from app.hosting_measurement import read_measurement
from app.test_cases.measurement_fixtures import MeasurementCase


class HostingMeasurementFilesystemCases(MeasurementCase):
    def test_actual_measurement_file_size_limit_duplicate_json_and_invalid_encoding(self):
        content = json.dumps(self.value)
        for size in [4 * 1024 * 1024 - 1, 4 * 1024 * 1024, 4 * 1024 * 1024 + 1]:
            self.store(content + " " * (size - len(content)))
            with self.subTest(size=size):
                if size > 4 * 1024 * 1024:
                    with self.assertRaises(ValueError):
                        read_measurement(self.server)
                else:
                    value, observed = read_measurement(self.server)
                    self.assertEqual(value, self.value)
                    self.assertEqual(observed.isoformat(), self.value["observed_at"])
        for content in ["{", '{"version":2,"version":2}', "[]", "null"]:
            self.store(content)
            with self.subTest(content=content), self.assertRaises(ValueError):
                read_measurement(self.server)
        self.path.write_bytes(b"\xff")
        with self.assertRaises(ValueError):
            read_measurement(self.server)

    def test_actual_measurement_owner_modes_links_and_directory_types_are_protected(self):
        original_uid = self.configuration["WEBSITE_DOMAIN_RECEIPT_UID"]
        for uid in [None, True, original_uid + 1]:
            self.configuration["WEBSITE_DOMAIN_RECEIPT_UID"] = uid
            with self.subTest(uid=uid), self.assertRaises(ValueError):
                read_measurement(self.server)
        self.configuration["WEBSITE_DOMAIN_RECEIPT_UID"] = original_uid
        for path in [self.metrics, self.path]:
            mode = path.stat().st_mode & 0o777
            path.chmod(mode | 0o022)
            with self.subTest(path=path.name), self.assertRaises(ValueError):
                read_measurement(self.server)
            path.chmod(mode)
        protected = self.directory / "own-protected.txt"
        protected.write_text("Own protected bytes")
        self.path.unlink()
        self.path.symlink_to(protected)
        with self.assertRaises(OSError):
            read_measurement(self.server)
        self.assertEqual(protected.read_text(), "Own protected bytes")
        self.path.unlink()
        self.path.mkdir()
        with self.assertRaises(ValueError):
            read_measurement(self.server)

    def test_linked_measurement_parent_is_rejected_and_failed_reads_leave_no_descriptors(self):
        self.store("{")
        before = len(os.listdir("/proc/self/fd"))
        for index in range(32):
            with self.subTest(index=index), self.assertRaises(ValueError):
                read_measurement(self.server)
        self.assertEqual(len(os.listdir("/proc/self/fd")), before)
        destination = self.metrics.with_name("own-metrics-target")
        self.metrics.rename(destination)
        self.metrics.symlink_to(destination, target_is_directory=True)
        with self.assertRaises(ValueError):
            read_measurement(self.server)
