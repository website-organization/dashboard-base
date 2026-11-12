import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from app.website_test_source import website_storage


class WebsiteStorageCases(unittest.TestCase):
    def setUp(self):
        self.storage = website_storage()
        self.directory = tempfile.TemporaryDirectory(prefix="own-website-storage-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def test_shared_website_slug_classes_reject_path_or_command_characters_before_storage_access(self):
        for slug in ["a", "0", "shop-2", "own-customer-site", "a" * 100]:
            with self.subTest(valid=slug):
                self.assertIsNone(self.storage.validate_slug(slug))
        for slug in ["", "A", "-a", "a-", "a--b", "../a", "a/b", "a\\b", "a b", "a\n", "a;id", "ä", "a\x00", None, 1, [], {}]:
            with self.subTest(invalid=slug), self.assertRaises((ValueError, TypeError)):
                self.storage.validate_slug(slug)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_shared_artifact_digest_binds_exact_file_bytes_and_rejects_missing_entry_and_symlinks(self):
        source = self.root / "artifact"
        source.mkdir()
        with self.subTest(missing_entry=True), self.assertRaises(ValueError):
            self.storage.digest_tree(source)
        (source / "index.html").write_bytes(b"own page")
        (source / "assets").mkdir()
        media = source / "assets/image.bin"
        media.write_bytes(b"own image\x00")
        expected = {"index.html": hashlib.sha256(b"own page").hexdigest(), "assets/image.bin": hashlib.sha256(media.read_bytes()).hexdigest()}
        with self.subTest(exact_bytes=True):
            self.assertEqual(self.storage.digest_tree(source), expected)
        media.write_bytes(b"changed image")
        with self.subTest(changed_bytes=True):
            changed = self.storage.digest_tree(source)
            self.assertEqual(changed["index.html"], expected["index.html"])
            self.assertNotEqual(changed["assets/image.bin"], expected["assets/image.bin"])
        for name, target in [("root-link", source), ("foreign-file", media), ("foreign-directory", source / "assets")]:
            link = self.root / name if name == "root-link" else source / name
            link.symlink_to(target)
            with self.subTest(symlink=name), self.assertRaises(ValueError):
                self.storage.digest_tree(link if name == "root-link" else source)
            link.unlink()

    def test_shared_publication_record_rejects_wrong_identity_types_and_size_boundary_without_changing_artifact(self):
        record = {"version": 1, "slug": "own-site", "commit": "a" * 40, "sequence": 7, "source_tree": "b" * 40}
        marker = self.root / ".website-release.json"
        with self.subTest(legacy_without_record=True):
            self.assertIsNone(self.storage.validate_publication(self.root, "own-site", "a" * 40, 7))
        for size in [None, 4095, 4096]:
            data = json.dumps(record)
            marker.write_text(data if size is None else data + " " * (size - len(data)))
            with self.subTest(valid_size=size):
                before = marker.read_bytes()
                self.assertIsNone(self.storage.validate_publication(self.root, "own-site", "a" * 40, 7))
                self.assertEqual(marker.read_bytes(), before)
        changes = [
            {"version": True},
            {"version": 0},
            {"version": 2},
            {"sequence": True},
            {"sequence": "7"},
            {"slug": "foreign"},
            {"commit": "c" * 40},
            {"sequence": 8},
            {"source_tree": None},
            {"source_tree": "b" * 39},
            {"source_tree": "B" * 40},
            {"extra": 1},
        ]
        for change in changes:
            marker.write_text(json.dumps({**record, **change}))
            with self.subTest(invalid=change), self.assertRaises(ValueError):
                self.storage.validate_publication(self.root, "own-site", "a" * 40, 7)
        for invalid in [[], None, {key: value for key, value in record.items() if key != "source_tree"}]:
            marker.write_text(json.dumps(invalid))
            with self.subTest(invalid_record=invalid), self.assertRaises(ValueError):
                self.storage.validate_publication(self.root, "own-site", "a" * 40, 7)
        marker.write_text(json.dumps(record) + " " * (4097 - len(json.dumps(record))))
        with self.subTest(over_size=True), self.assertRaises(ValueError):
            self.storage.validate_publication(self.root, "own-site", "a" * 40, 7)
        marker.unlink()
        target = self.root / "outside-record"
        target.write_text(json.dumps(record))
        marker.symlink_to(target)
        with self.subTest(symlink=True), self.assertRaises(ValueError):
            self.storage.validate_publication(self.root, "own-site", "a" * 40, 7)
        self.assertEqual(json.loads(target.read_text()), record)

    def test_shared_active_release_requires_exact_managed_link_and_retains_version_identity(self):
        current = self.root / "current"
        with self.subTest(no_current=True):
            self.assertIsNone(self.storage.active_release(self.root))
        current.write_text("own existing data")
        with self.subTest(regular_file=True), self.assertRaises(ValueError):
            self.storage.active_release(self.root)
        self.assertEqual(current.read_text(), "own existing data")
        current.unlink()
        for target in ["releases/000000000007-" + "a" * 40, "releases/000000000000-" + "b" * 40]:
            current.symlink_to(target)
            with self.subTest(valid=target):
                self.assertEqual(self.storage.active_release(self.root), (int(target[9:21]), target[22:]))
                self.assertEqual(current.readlink(), Path(target))
            current.unlink()
        for target in ["../foreign", "/tmp/foreign", "releases/7-" + "a" * 40, "releases/000000000007-" + "A" * 40, "releases/" + "a" * 40]:
            current.symlink_to(target)
            with self.subTest(invalid=target), self.assertRaises(ValueError):
                self.storage.active_release(self.root)
            self.assertEqual(current.readlink(), Path(target))
            current.unlink()
