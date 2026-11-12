import io
import json
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.controller_test_source import controller_module
from app.test_cases.controller_values import artifact


class ActualControllerArchiveProcessCases(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="own-controller-archive-")))
        self.archive_rules = controller_module("production_archive")
        self.error = controller_module("domain_registry").DomainConfigurationError
        self.descriptor = artifact()
        self.metadata = json.dumps({key: self.descriptor[key] for key in ["slug", "commit", "sequence", "source_tree"]} | {"version": 1}).encode()

    def make_archive(self, total_bytes=None, member_count=2):
        archive = self.root / "bounded.tar"
        with tarfile.open(archive, "w:") as package:
            for name, content in [("index.html", b"Own page"), (".website-release.json", self.metadata)]:
                member = tarfile.TarInfo(name)
                member.size = len(content)
                package.addfile(member, io.BytesIO(content))
            if total_bytes is not None:
                payload = self.root / "sparse-payload"
                with payload.open("wb") as stream:
                    stream.truncate(total_bytes - len(self.metadata) - len(b"Own page"))
                member = tarfile.TarInfo("payload.bin")
                member.size = payload.stat().st_size
                with payload.open("rb") as stream:
                    package.addfile(member, stream)
            else:
                for index in range(member_count - 2):
                    package.addfile(tarfile.TarInfo(f"own-empty-{index:05}.txt"), io.BytesIO())
        return archive, {**self.descriptor, "archive_sha256": self.archive_rules.file_digest(archive)}

    def test_real_archive_expanded_size_at_limit_and_adjacent_bytes(self):
        for difference in [-1, 0, 1]:
            with self.subTest(bytes_from_limit=difference), TemporaryDirectory(dir=self.root) as location:
                total = 256 * 1024 * 1024 + difference
                archive, descriptor = self.make_archive(total_bytes=total)
                destination = Path(location)
                if difference > 0:
                    with self.assertRaises(self.error):
                        self.archive_rules.extract_archive(archive, destination, descriptor)
                    self.assertEqual(list(destination.iterdir()), [])
                else:
                    files = self.archive_rules.extract_archive(archive, destination, descriptor)
                    self.assertEqual(set(files), {"index.html", ".website-release.json", "payload.bin"})
                    self.assertEqual(sum(path.stat().st_size for path in destination.iterdir()), total)
                    self.assertEqual(self.archive_rules.tree_manifest(destination), files)

    def test_real_archive_member_count_at_limit_and_adjacent_entries(self):
        for count in [9999, 10000, 10001]:
            with self.subTest(member_count=count), TemporaryDirectory(dir=self.root) as location:
                archive, descriptor = self.make_archive(member_count=count)
                destination = Path(location)
                if count > 10000:
                    with self.assertRaises(self.error):
                        self.archive_rules.extract_archive(archive, destination, descriptor)
                    self.assertEqual(list(destination.iterdir()), [])
                else:
                    files = self.archive_rules.extract_archive(archive, destination, descriptor)
                    self.assertEqual(len(files), count)
                    self.assertEqual(self.archive_rules.tree_manifest(destination), files)
