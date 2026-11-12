import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from app.hosting_allocation import ensure_customer_hosting, publication_bytes
from app.hosting_policy import megabyte
from app.website_publication import PublicationUnavailable


class HostingArtifactBoundaryCases(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="goal-own-artifact-boundary-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.root = self.directory / "own-release"
        self.root.mkdir()
        self.snapshot = {"slug": "own-artifact", "commit": "a" * 40, "sequence": 1, "source_tree": None}
        lookup = patch("app.hosting_allocation.publication_source_directory", return_value=(self.snapshot, self.root))
        lookup.start()
        self.addCleanup(lookup.stop)

    def test_actual_missing_or_emptied_release_is_unavailable_instead_of_zero_sized_publication(self):
        for exists in (True, False):
            with self.subTest(directory_exists=exists):
                if not exists:
                    self.root.rmdir()
                with self.assertRaises(PublicationUnavailable):
                    publication_bytes(self.snapshot)

    def test_actual_file_size_has_exact_256_megabyte_limit_with_one_byte_on_each_side(self):
        (self.root / "index.html").write_bytes(b"x")
        artifact = self.root / "own-large-file"
        for total, accepted in [(256 * megabyte - 1, True), (256 * megabyte, True), (256 * megabyte + 1, False)]:
            with artifact.open("wb") as output:
                output.truncate(total - 1)
            with self.subTest(actual_bytes=total):
                if accepted:
                    self.assertEqual(publication_bytes(self.snapshot), total)
                else:
                    with self.assertRaises(PublicationUnavailable):
                        publication_bytes(self.snapshot)

    def test_actual_entry_count_has_exact_ten_thousand_limit_including_files_and_directories(self):
        for number in range(9999):
            (self.root / f"own-{number}").write_bytes(b"x")
        self.assertEqual(publication_bytes(self.snapshot), 9999)
        (self.root / "own-nested-directory").mkdir()
        self.assertEqual(publication_bytes(self.snapshot), 9999)
        (self.root / "own-nested-directory" / "extra").write_bytes(b"x")
        with self.assertRaises(PublicationUnavailable):
            publication_bytes(self.snapshot)

    def test_actual_file_and_directory_links_are_rejected_without_reading_external_content(self):
        external = self.directory / "own-unrelated"
        external.mkdir()
        (external / "content").write_bytes(b"own unchanged unrelated bytes")
        for target in [external / "content", external]:
            with self.subTest(target=target.name):
                link = self.root / "own-link"
                link.symlink_to(target)
                with self.assertRaises(PublicationUnavailable):
                    publication_bytes(self.snapshot)
                link.unlink()
                self.assertEqual((external / "content").read_bytes(), b"own unchanged unrelated bytes")

    def test_actual_nested_regular_files_are_summed_without_counting_directory_bytes_or_modifying_content(self):
        child = self.root / "assets"
        child.mkdir()
        (self.root / "index.html").write_bytes(b"own entry")
        (child / "image.bin").write_bytes(b"own image")
        self.assertEqual(publication_bytes(self.snapshot), len(b"own entryown image"))
        self.assertEqual((self.root / "index.html").read_bytes(), b"own entry")
        self.assertEqual((child / "image.bin").read_bytes(), b"own image")

    def test_actual_disappeared_release_maps_to_artifact_unavailable_before_any_reservation_or_database_access(self):
        self.root.rmdir()
        customer, domain = SimpleNamespace(id="own-no-database"), SimpleNamespace(publish_error=None)
        with patch("app.payment_coverage.domain_payment", return_value=True), patch("app.domain_state.domain_candidate", return_value=self.snapshot):
            self.assertFalse(ensure_customer_hosting(customer, domain))
        self.assertEqual(domain.publish_error, "HOSTING_ARTIFACT_UNAVAILABLE")
