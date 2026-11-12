import hashlib
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from app.website_test_source import read_website_source, website_source


class WebsiteSourceCases(unittest.TestCase):
    def test_pinned_shared_website_source_rejects_missing_altered_foreign_and_linked_files_before_loading(self):
        with tempfile.TemporaryDirectory(prefix="own-shared-source-") as temporary:
            root = Path(temporary)
            scripts = root / "scripts"
            scripts.mkdir()
            source = scripts / "storage.py"
            source.write_text("own_source_identity = 'own fixture'\n")
            record = {
                "repository": "website-organization/bievjucs-websites",
                "commit": "a" * 40,
                "files": {"scripts/storage.py": hashlib.sha256(source.read_bytes()).hexdigest()},
            }
            marker = root / "manifest.json"
            with self.subTest(missing_manifest=True), self.assertRaises(RuntimeError):
                read_website_source(root)
            marker.write_text(json.dumps(record))
            with self.subTest(valid=True):
                self.assertEqual(read_website_source(root), (root, record))
                self.assertEqual(json.loads(marker.read_text()), record)
            changes = [
                {"repository": "foreign"},
                {"commit": None},
                {"commit": "a" * 39},
                {"commit": "A" * 40},
                {"files": []},
                {"files": {}},
                {"files": {"scripts/storage.py": None}},
                {"files": {"scripts/storage.py": "g" * 64}},
                {"files": {"scripts/storage.py": "a" * 64}},
                {"files": {"../storage.py": "a" * 64}},
                {"files": {"scripts/missing.py": "a" * 64}},
                {"extra": True},
            ]
            for change in changes:
                marker.write_text(json.dumps({**deepcopy(record), **change}))
                with self.subTest(invalid=change), self.assertRaises(RuntimeError):
                    read_website_source(root)
            marker.write_text(json.dumps(record))
            original = source.read_bytes()
            source.write_text("own_source_identity = 'changed fixture'\n")
            with self.subTest(changed_bytes=True), self.assertRaises(RuntimeError):
                read_website_source(root)
            source.write_bytes(original)
            extra = scripts / "unexpected.py"
            extra.write_text("own_unexpected = True\n")
            with self.subTest(extra_file=True), self.assertRaises(RuntimeError):
                read_website_source(root)
            extra.unlink()
            target = root / "outside.py"
            source.rename(target)
            source.symlink_to(target)
            with self.subTest(linked_source=True), self.assertRaises(RuntimeError):
                read_website_source(root)
            source.unlink()
            target.rename(source)
            target = root / "outside.json"
            marker.rename(target)
            marker.symlink_to(target)
            with self.subTest(linked_manifest=True), self.assertRaises(RuntimeError):
                read_website_source(root)
            marker.unlink()
            target.rename(marker)
            marker.write_bytes(b" " * 65537)
            with self.subTest(oversize=True), self.assertRaises(RuntimeError):
                read_website_source(root)
        directory, actual = website_source()
        with self.subTest(actual_pinned_source=True):
            self.assertEqual(actual["repository"], "website-organization/bievjucs-websites")
            self.assertIn("scripts/storage.py", actual["files"])
            self.assertTrue(directory.is_dir())
