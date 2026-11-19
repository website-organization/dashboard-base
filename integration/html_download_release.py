import hashlib

from app.preview_release import prepare_checked_release
from app.test_cases.source_fixtures import source_page
from app.website_publication import PublicationUnavailable
from integration.preview_release_fixtures import PreviewReleaseCase


class HtmlDownloadReleaseCases(PreviewReleaseCase):
    def test_real_commit_binds_exported_html_artifact_bytes_and_rejects_a_stale_source_plan_before_publication(self):
        with self.repository(changed=False) as repository:
            source = (repository.site / "index.html").read_bytes()
            planned = {"sha256": hashlib.sha256(source).hexdigest(), "bytes": len(source)}
            self.progress.save(
                self.progress.state["stage"],
                source={"pages": [source_page(source.decode())]},
                source_downloads=[{"kind": "HTML_PAGE", "path": "index.html", "url": "https://own-source.example.invalid/"}],
                function_planning={"download_files": {"index.html": planned}},
            )
            commit = repository.git("rev-parse", "HEAD")
            identity = prepare_checked_release(self.progress, repository, commit)
            self.assertEqual(self.progress.state["validated_downloads"], {"identity": identity, "files": {"index.html": planned}})
            self.assertEqual(prepare_checked_release(self.progress, repository, commit), identity)
            self.progress.state["function_planning"]["download_files"]["index.html"] = {**planned, "sha256": "f" * 64}
            with self.assertRaisesRegex(PublicationUnavailable, "Quellinhalt"):
                prepare_checked_release(self.progress, repository, commit)
