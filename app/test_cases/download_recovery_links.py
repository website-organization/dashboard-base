import hashlib
from copy import deepcopy
from unittest.mock import patch

from app.source_download_migrations import document_migrations
from app.source_link_cleanup import normalize_source_links
from app.source_preservation import check_source_preservation
from app.test_cases.source_fixtures import source_page, viewport
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_validation import SiteValidationError


class DownloadRecoveryLinkCases(WorkspaceCase):
    def fixture(self):
        url, migration = next(iter(document_migrations.items()))
        content = b"Own independently verified replacement PDF bytes"
        digest = hashlib.sha256(content).hexdigest()
        override = patch.dict(migration, target_sha256=digest)
        override.start()
        self.addCleanup(override.stop)
        page = source_page('<a href="' + url + '">Original PDF</a>')
        source = {"source_url": page["url"], "pages": [page]}
        record = {
            "kind": "FILE",
            "url": url,
            "path": "assets/own.pdf",
            "bytes": len(content),
            "sha256": digest,
            "source_sha256": digest,
            "content_type": "application/pdf",
            "final_url": migration["target_url"],
            "recovery": {"policy": 1, "original_status": 404, "original_url": url, "evidence_sha256": "a" * 64, **migration},
        }
        self.workspace.receive_media({record["path"]: content})
        html = '<a href="' + migration["reference_url"] + '">Herkunft</a>'
        html += '<a href="https://other.example.invalid/">Fremd</a>'
        html += '<a href="' + migration["target_url"] + '">Direkter externer Download</a>'
        self.write("index.html", html.encode())
        return source, record, html

    def test_verified_replacement_reference_survives_cleanup_without_authorizing_other_links_or_remote_download(self):
        source, record, html = self.fixture()
        before = deepcopy(record)
        without = normalize_source_links(self.workspace, source)
        self.assertEqual(without["removed_unapproved_links"], 3)
        self.write("index.html", html.encode())
        checked = normalize_source_links(self.workspace, source, [record])
        self.assertEqual(checked["removed_unapproved_links"], 2)
        actual = self.workspace.files()["index.html"].decode()
        self.assertIn('href="' + record["recovery"]["reference_url"] + '"', actual)
        self.assertNotIn('href="https://other.example.invalid/', actual)
        self.assertNotIn('href="' + record["final_url"] + '"', actual)
        self.assertEqual(normalize_source_links(self.workspace, source, [record])["removed_unapproved_links"], 0)
        self.assertEqual(record, before)
        self.write("index.html", (viewport + '<a href="/assets/own.pdf">Original PDF</a>' + actual).encode())
        with self.assertRaises(SiteValidationError) as failure:
            check_source_preservation(self.workspace, source, [{key: value for key, value in record.items() if key != "recovery"}])
        self.assertIn("unexpected-external-link", [issue["code"] for issue in failure.exception.feedback["issues"]])
        self.assertEqual(check_source_preservation(self.workspace, source, [record])["original_links"], "PASSED")

    def test_foreign_or_changed_recovery_metadata_and_missing_or_altered_pdf_never_authorize_reference(self):
        source, record, _ = self.fixture()
        for mutation in ["url", "reference", "digest", "missing", "bytes"]:
            candidate = deepcopy(record)
            if mutation == "url":
                candidate["url"] += "?foreign"
            elif mutation == "reference":
                candidate["recovery"]["reference_url"] = "https://other.example.invalid/"
            elif mutation == "digest":
                candidate["sha256"] = "f" * 64
            elif mutation == "missing":
                candidate["path"] = "assets/missing.pdf"
            else:
                candidate["bytes"] += 1
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                normalize_source_links(self.workspace, source, [candidate])
