import hashlib
from unittest.mock import patch

from app.database import database
from app.media_cache import media_assets
from app.media_process import MediaUnavailable
from app.models import JobLog, WebsiteAsset, WebsiteBuild
from app.source_downloads import prepare_source_downloads
from integration.fixtures import approved_customer
from integration.media_cache_fixtures import MediaCacheCase, own_image


class SourceDownloadCases(MediaCacheCase):
    def setUp(self):
        super().setUp()
        self.download_url = "https://own.example.invalid/file.asp"
        source = self.progress.state["source"]
        source["pages"][0]["url"] = "https://own.example.invalid/page"
        source["pages"][0]["interactive_elements"] = [
            {"tag": "a", "attributes": {"href": self.download_url, "download": "true"}},
            {"tag": "a", "attributes": {"href": self.download_url + "#duplicate", "download": "true"}},
        ]
        self.progress.save("GENERATED", source=source)
        self.download_content, self.download_name = self.content, "Original file.png"
        boundary = patch("app.source_downloads.collect_public_media", side_effect=self.download)
        self.downloader = boundary.start()
        self.addCleanup(boundary.stop)

    def download(self, url, **options):
        self.assertEqual(options, {"timeout": 50, "response_filename": True})
        digest = hashlib.sha256(self.download_content).hexdigest()
        return {
            "extension": ".png",
            "content_type": "image/png",
            "source_sha256": digest,
            "sha256": digest,
            "final_url": url,
            "filename": self.download_name,
        }, self.download_content

    def test_original_download_is_prepared_once_with_exact_name_bytes_and_reused_by_normal_media_processing(self):
        self.progress.save("GENERATING", generation_next_page=1)
        records = prepare_source_downloads(self.progress, self.workspace)
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual((record["url"], record["filename"]), (self.download_url, self.download_name))
        self.assertEqual(self.workspace.files()[record["path"]], self.content)
        fresh = self.fresh_workspace()
        logs = database.session.query(JobLog).filter_by(job_id=self.job_id).count()
        self.assertEqual(prepare_source_downloads(self.progress, fresh), records)
        self.assertEqual(database.session.query(JobLog).filter_by(job_id=self.job_id).count(), logs)
        self.assertEqual((self.progress.state["stage"], self.progress.state["generation_next_page"]), ("GENERATING", 1))
        self.assertEqual(fresh.files()[record["path"]], self.content)
        self.assertEqual(media_assets(self.progress, fresh)["media_files"], 2)
        self.assertEqual(fresh.files()[record["path"]], self.content)
        self.downloader.assert_called_once_with(self.download_url, timeout=50, response_filename=True)

    def test_corrupt_download_restores_only_when_original_bytes_and_response_filename_still_match(self):
        record = prepare_source_downloads(self.progress, self.workspace)[0]
        asset = database.session.query(WebsiteAsset).filter_by(path=record["path"]).one()
        asset.content = b"corrupt own cache"
        database.session.commit()
        for changed in ["bytes", "filename"]:
            self.download_content = own_image((4, 5, 6)) if changed == "bytes" else self.content
            self.download_name = "Changed.png" if changed == "filename" else record["filename"]
            with self.subTest(changed=changed), self.assertRaises(MediaUnavailable):
                prepare_source_downloads(self.progress, self.fresh_workspace())
            self.assertEqual(asset.content, b"corrupt own cache")
            self.assertEqual(asset.sha256, record["sha256"])
        self.download_content, self.download_name = self.content, record["filename"]
        fresh = self.fresh_workspace()
        self.assertEqual(prepare_source_downloads(self.progress, fresh), [record])
        self.assertEqual(asset.content, self.content)
        self.assertEqual(fresh.files()[record["path"]], self.content)

    def test_foreign_build_download_cache_is_neither_borrowed_nor_changed(self):
        other = approved_customer(2)
        other_build = database.session.query(WebsiteBuild).filter_by(customer_id=other.id).one()
        path = "assets/download-" + hashlib.sha256(self.download_url.encode()).hexdigest()[:20] + ".png"
        foreign = self.cache(path=path, url=self.download_url, build_id=other_build.id)
        records = prepare_source_downloads(self.progress, self.workspace)
        self.assertEqual(records[0]["path"], path)
        self.assertEqual(database.session.query(WebsiteAsset).filter_by(build_id=self.build.id).count(), 1)
        self.assertEqual(database.session.get(WebsiteAsset, foreign.id).content, self.content)
        self.downloader.assert_called_once_with(self.download_url, timeout=50, response_filename=True)

    def test_original_html_download_targets_its_own_generated_page_without_copying_remote_html_as_a_binary(self):
        source = self.progress.state["source"]
        url = source["pages"][0]["url"]
        source["pages"][0]["interactive_elements"] = [{"tag": "a", "attributes": {"href": url, "download": "true"}}]
        self.progress.save("GENERATING", source=source)
        original = b"<!doctype html><h1>Original document</h1>"
        with patch("app.source_document_downloads.fetch_public", return_value=(url, "text/html; charset=UTF-8", original)) as original_fetch:
            records = prepare_source_downloads(self.progress, self.workspace)
            self.assertEqual(prepare_source_downloads(self.progress, self.workspace), records)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["kind"], "HTML_PAGE")
        self.assertEqual(records[0]["path"], "index.html")
        self.assertEqual(records[0]["source_sha256"], hashlib.sha256(original).hexdigest())
        self.assertIsNone(records[0]["filename"])
        original_fetch.assert_called_once()
        self.assertEqual(self.progress.state["stage"], "GENERATING")
        self.assertEqual(self.workspace.files(), {"index.html": b"Own index"})
        self.assertEqual(database.session.query(WebsiteAsset).count(), 0)
        self.downloader.assert_not_called()
