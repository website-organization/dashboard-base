import os
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from app.website_test_source import website_storage


class WebsiteFirstPublicationCases(unittest.TestCase):
    def setUp(self):
        self.storage = website_storage()
        self.temporary = tempfile.TemporaryDirectory(prefix="own-first-publication-")
        self.addCleanup(self.temporary.cleanup)
        self.site = Path(self.temporary.name)
        self.releases = self.site / "releases"
        self.releases.mkdir()
        self.marker = self.site / ".first-published-at"

    def release(self, sequence, timestamp):
        target = self.releases / (f"{sequence:012d}-" + "a" * 40)
        target.mkdir()
        os.utime(target, (timestamp, timestamp))
        return target

    def test_original_publication_age_survives_update_and_legacy_migration_uses_earliest_actual_release(self):
        with self.subTest(no_active_release=True):
            self.storage.record_first_publication(self.site)
            self.assertFalse(self.marker.exists())
        older = self.release(1, 1_000_000)
        current = self.release(2, 2_000_000)
        link = self.site / "current"
        link.symlink_to("releases/" + current.name)
        os.utime(link, (3_000_000, 3_000_000), follow_symlinks=False)
        (self.releases / ("000000000000-" + "b" * 40)).symlink_to(older)
        with self.subTest(legacy_uses_real_earliest=True):
            self.storage.record_first_publication(self.site)
            self.assertEqual(datetime.fromisoformat(self.marker.read_text().strip()), datetime.fromtimestamp(1_000_000, UTC))
        original = self.marker.read_bytes()
        link.unlink()
        newer = self.release(3, 4_000_000)
        link.symlink_to("releases/" + newer.name)
        with self.subTest(update_never_rejuvenates_demo=True):
            self.storage.record_first_publication(self.site, legacy=False)
            self.assertEqual(self.marker.read_bytes(), original)
        self.marker.unlink()
        os.utime(link, (5_000_000, 5_000_000), follow_symlinks=False)
        with self.subTest(new_publication_uses_current_switch=True):
            self.storage.record_first_publication(self.site, legacy=False)
            self.assertEqual(datetime.fromisoformat(self.marker.read_text().strip()), datetime.fromtimestamp(5_000_000, UTC))

    def test_first_publication_marker_rejects_corruption_and_links_without_overwriting_existing_date(self):
        valid = "2026-01-01T00:00:00+00:00"
        for size in [99, 100]:
            self.marker.write_text(valid + " " * (size - len(valid)))
            before = self.marker.read_bytes()
            with self.subTest(valid_boundary=size):
                self.storage.record_first_publication(self.site)
                self.assertEqual(self.marker.read_bytes(), before)
        for value in ["", "invalid", "2026-01-01T00:00:00", valid + " " * (101 - len(valid))]:
            self.marker.write_text(value)
            with self.subTest(invalid=value[:30]), self.assertRaises(ValueError):
                self.storage.record_first_publication(self.site)
            self.assertEqual(self.marker.read_text(), value)
        self.marker.unlink()
        self.marker.mkdir()
        with self.subTest(directory=True), self.assertRaises(ValueError):
            self.storage.record_first_publication(self.site)
        self.marker.rmdir()
        target = self.site / "foreign-marker"
        target.write_text(valid)
        self.marker.symlink_to(target)
        with self.subTest(symlink=True), self.assertRaises(ValueError):
            self.storage.record_first_publication(self.site)
        self.assertEqual(target.read_text(), valid)
