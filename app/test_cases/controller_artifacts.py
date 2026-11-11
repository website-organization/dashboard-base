import hashlib
import json
import os
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.controller_test_source import controller_module
from app.test_cases.controller_values import archive_package, artifact


class ControllerArtifactCases(unittest.TestCase):
    def setUp(self):
        self.module = controller_module("production_archive")
        self.descriptors = controller_module("artifact_record")
        self.error = controller_module("domain_registry").DomainConfigurationError
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="own-controller-")))

    def test_artifact_identity_and_exact_version_boundaries(self):
        for changes in [{"sequence": 0}, {"sequence": 999999999999}, {"slug": "a" * 80}]:
            with self.subTest(valid=changes):
                self.assertTrue(self.descriptors.artifact_descriptor(artifact(**changes)))
        for changes in [
            {"sequence": -1},
            {"sequence": 1000000000000},
            {"sequence": True},
            {"sequence": "1"},
            {"slug": "a" * 81},
            {"slug": "../outside"},
            {"slug": "Own-Site"},
            {"slug": ""},
            {"commit": "a" * 39},
            {"commit": "A" * 40},
            {"source_tree": None},
            {"archive_sha256": "c" * 63},
            {"extra": 1},
        ]:
            with self.subTest(invalid=changes):
                self.assertFalse(self.descriptors.artifact_descriptor(artifact(**changes)))

    def test_extract_and_existing_verification_preserve_exact_files(self):
        archive, descriptor = archive_package(self.root)
        destination = self.root / "release"
        destination.mkdir(mode=0o755)
        files = self.module.extract_archive(archive, destination, descriptor)
        self.assertEqual(files["index.html"], hashlib.sha256(b"<h1>Own isolated website</h1>").hexdigest())
        self.assertEqual(set(files), {"index.html", ".website-release.json"})
        original = {path.name: path.read_bytes() for path in destination.iterdir()}
        self.assertEqual(self.module.extract_archive(archive, destination, descriptor, verify_existing=True), files)
        self.assertEqual({path.name: path.read_bytes() for path in destination.iterdir()}, original)
        (destination / "index.html").write_bytes(b"own altered file")
        with self.assertRaises(self.error):
            self.module.extract_archive(archive, destination, descriptor, verify_existing=True)
        self.assertEqual((destination / "index.html").read_bytes(), b"own altered file")

    def test_archive_traversal_links_special_files_and_duplicates_rejected_before_writes(self):
        for index, entries in enumerate(
            [
                [("../outside", b"escape")],
                [("/outside", b"escape")],
                [("a/../outside", b"escape")],
                [("./index.html", b"escape")],
                [("a//file", b"escape")],
                [("index.html", b"one"), ("index.html", b"two")],
                [("link", (tarfile.SYMTYPE, "../outside"))],
                [("link", (tarfile.LNKTYPE, "../outside"))],
                [("pipe", (tarfile.FIFOTYPE, ""))],
                [("device", (tarfile.CHRTYPE, ""))],
            ]
        ):
            with self.subTest(entries=entries):
                archive, descriptor = archive_package(self.root, entries)
                destination = self.root / f"rejected-{index}"
                destination.mkdir()
                with self.assertRaises(self.error):
                    self.module.extract_archive(archive, destination, descriptor)
                self.assertEqual(list(destination.iterdir()), [])
                self.assertFalse((self.root / "outside").exists())

    def test_archive_checksum_and_compressed_size_limit_reject_without_extraction(self):
        archive, descriptor = archive_package(self.root)
        destination = self.root / "release"
        destination.mkdir()
        with self.assertRaises(self.error):
            self.module.extract_archive(archive, destination, {**descriptor, "archive_sha256": "0" * 64})
        with archive.open("r+b") as output:
            output.truncate(300 * 1024 * 1024 + 1)
        with self.assertRaises(self.error):
            self.module.extract_archive(archive, destination, descriptor)
        self.assertEqual(list(destination.iterdir()), [])

    def test_archive_rejects_wrong_release_identity_and_empty_entry_page(self):
        metadata = {"version": 1, "slug": "other-site", "commit": "a" * 40, "source_tree": "b" * 40, "sequence": 1}
        for index, entries in enumerate(
            [
                [("index.html", b"Own page"), (".website-release.json", json.dumps(metadata).encode())],
                [("index.html", b""), (".website-release.json", json.dumps({**metadata, "slug": "own-unit-site"}).encode())],
            ]
        ):
            with self.subTest(index=index):
                archive, descriptor = archive_package(self.root, entries)
                destination = self.root / f"invalid-release-{index}"
                destination.mkdir()
                with self.assertRaises(self.error):
                    self.module.extract_archive(archive, destination, descriptor)

    def test_tree_manifest_rejects_linked_roots_and_nonregular_entries(self):
        root = self.root / "release"
        root.mkdir()
        (root / "index.html").write_bytes(b"Own page")
        link = self.root / "linked-release"
        link.symlink_to(root, target_is_directory=True)
        with self.assertRaises(self.error):
            self.module.tree_manifest(link)
        (root / "linked.html").symlink_to(root / "index.html")
        with self.assertRaises(self.error):
            self.module.tree_manifest(root)
        (root / "linked.html").unlink()
        os.mkfifo(root / "pipe")
        with self.assertRaises(self.error):
            self.module.tree_manifest(root)

    def test_publication_directory_permissions_checked_before_mutation(self):
        root = self.root / "release"
        root.mkdir(mode=0o700)
        child = root / "assets"
        child.mkdir(mode=0o700)
        child.chmod(0o777)
        with self.assertRaises(self.error):
            self.module.publication_directories(root)
        self.assertEqual(root.stat().st_mode & 0o777, 0o700)
        child.chmod(0o700)
        self.module.publication_directories(root)
        self.assertEqual((root.stat().st_mode & 0o777, child.stat().st_mode & 0o777), (0o755, 0o755))
