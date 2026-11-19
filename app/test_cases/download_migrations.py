import hashlib
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.download_filename import response_download_filename
from app.function_download_filename import binary_download_filename
from app.generation_downloads import generation_downloads
from app.media_process import MediaHttpUnavailable, MediaUnavailable
from app.source_download_migrations import document_migrations, recover_source_download, recovered_download_valid
from app.source_downloads import collect_source_download
from app.test_cases.source_fixtures import source_page


class DownloadMigrationCases(TestCase):
    def setUp(self):
        self.url, self.migration = next(iter(document_migrations.items()))
        self.content = b"Own verified PDF bytes"
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.override = patch.dict(self.migration, target_sha256=self.digest)
        self.override.start()
        self.addCleanup(self.override.stop)
        self.evidence = ('<a href="' + self.migration["reference_url"] + '">' + self.migration["reference_title"] + "</a>").encode()
        self.metadata = {
            "extension": ".pdf",
            "content_type": "application/pdf",
            "sha256": self.digest,
            "source_sha256": self.digest,
            "final_url": self.migration["target_url"],
            "filename": "Ärzte-ZV.pdf",
        }

    def recover(self, evidence=None, metadata=None, content=None):
        response = (self.migration["evidence_url"], "text/html", self.evidence if evidence is None else evidence)
        with (
            patch("app.source_download_migrations.fetch_public", return_value=response) as reference,
            patch("app.source_download_migrations.collect_public_media", return_value=(metadata or self.metadata, content or self.content)),
        ):
            result = recover_source_download(self.url, MediaHttpUnavailable(404))
        reference.assert_called_once_with(self.migration["evidence_url"], maximum_bytes=1048576, timeout=20, allow_gzip=True, html_only=True)
        return result

    def test_document_recovery_preserves_original_failure_and_pins_publisher_evidence_target_bytes_and_metadata(self):
        metadata, content = self.recover()
        self.assertEqual(content, self.content)
        self.assertTrue(recovered_download_valid(metadata, self.url))
        self.assertEqual(
            metadata["recovery"],
            {
                "policy": 1,
                "original_status": 404,
                "original_url": self.url,
                "evidence_sha256": hashlib.sha256(self.evidence).hexdigest(),
                **self.migration,
            },
        )
        with (
            patch("app.source_downloads.collect_public_media", side_effect=MediaHttpUnavailable(404)),
            patch("app.source_downloads.recover_source_download", return_value=(metadata, content)) as correction,
        ):
            self.assertEqual(collect_source_download(self.url), (metadata, content))
        self.assertEqual(correction.call_args.args[0], self.url)

    def test_unregistered_urls_authentication_failures_rate_limits_and_temporary_failures_never_use_replacements(self):
        for url, status in [(self.url, 401), (self.url, 403), (self.url, 429), (self.url, 500), (self.url + "?other", 404)]:
            error = MediaHttpUnavailable(status)
            with self.subTest(url=url, status=status), patch("app.source_download_migrations.fetch_public") as fetch:
                with self.assertRaises(MediaHttpUnavailable) as failure:
                    recover_source_download(url, error)
                self.assertIs(failure.exception, error)
                fetch.assert_not_called()

    def test_missing_publisher_reference_changed_title_target_and_bytes_reject_recovery(self):
        for evidence in [b"<p>No reference</p>", self.evidence.replace(b"Vertrags", b"Other"), self.evidence.replace(b"BJNR", b"Other")]:
            with self.subTest(evidence=evidence), self.assertRaises(MediaUnavailable):
                self.recover(evidence=evidence)
        for metadata, content in [
            ({**self.metadata, "final_url": "https://other.example.invalid/file.pdf"}, self.content),
            ({**self.metadata, "sha256": "f" * 64}, self.content),
            (self.metadata, b"Other bytes"),
        ]:
            with self.subTest(metadata=metadata, content=content), self.assertRaises(MediaUnavailable):
                self.recover(metadata=metadata, content=content)

    def test_cached_recovery_cannot_lose_its_original_status_evidence_identity_or_exact_document(self):
        original, _ = self.recover()
        for field, value in [
            ("policy", True),
            ("original_status", 200),
            ("original_url", "other"),
            ("target_url", "other"),
            ("target_sha256", "f" * 64),
            ("evidence_sha256", "bad"),
            ("reference_title", "Other"),
        ]:
            candidate = deepcopy(original)
            candidate["recovery"][field] = value
            with self.subTest(field=field):
                self.assertFalse(recovered_download_valid(candidate, self.url))
        self.assertFalse(recovered_download_valid(original, "https://other.example.invalid/file.pdf"))
        self.assertTrue(recovered_download_valid(self.metadata, self.url))

    def test_download_name_uses_native_final_url_when_response_has_no_filename_and_rejects_encoded_paths(self):
        self.assertEqual(response_download_filename("", "https://own.example.invalid/%C3%84rzte-ZV.pdf?version=2"), "Ärzte-ZV.pdf")
        self.assertEqual(response_download_filename('attachment; filename="Original.pdf"', self.url), "Original.pdf")
        self.assertIsNone(response_download_filename(""))
        record = {**self.metadata, "filename": None}
        final = record["final_url"]
        element = {"attributes": {"download": "Eigene Anleitung"}}
        self.assertEqual(binary_download_filename(record, element, final), "Eigene Anleitung.pdf")
        self.assertEqual(binary_download_filename(record, element, "https://other.example.invalid/page"), "Ärzte-ZV.pdf")
        self.assertEqual(binary_download_filename(self.metadata, element, final), "Ärzte-ZV.pdf")
        for path in ["folder%2Ffile.pdf", "file%5Cname.pdf", "file%00.pdf", "", "%2E%2E"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                response_download_filename("", "https://own.example.invalid/" + path)
        url = "https://own.example.invalid/original.pdf"
        pages = [
            source_page('<a href="' + url + '" download="' + name + '">PDF</a>', "https://own.example.invalid/")
            for name in ["Erste Anleitung", "Zweite Anleitung"]
        ]
        pages[1]["url"] += "second"
        record = {**self.metadata, "kind": "FILE", "url": url, "final_url": url, "filename": None}
        state = {"source": {"pages": pages}, "source_downloads": [record]}
        before = deepcopy(state)
        combined = generation_downloads(state)[0]
        self.assertIsNone(combined["filename"])
        self.assertEqual([entry["filename"] for entry in combined["download_names"]], ["Erste Anleitung.pdf", "Zweite Anleitung.pdf"])
        own = generation_downloads(state, [pages[0]])[0]
        self.assertEqual((own["filename"], own["response_filename"]), ("Erste Anleitung.pdf", None))
        self.assertEqual(state, before)
