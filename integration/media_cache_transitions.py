from app.database import database
from app.media_cache import media_assets
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from integration.media_cache_fixtures import MediaCacheCase, own_image


class ActualMediaCacheTransitionCases(MediaCacheCase):
    def test_actual_failed_download_never_reports_media_ready_and_retry_caches_once(self):
        self.transport.side_effect = MediaUnavailable("Own controlled remote failure")
        with self.assertRaises(MediaUnavailable):
            media_assets(self.progress, self.workspace)
        self.assertEqual(database.session.query(WebsiteAsset).count(), 0)
        self.assertEqual(self.progress.state["stage"], "GENERATED")
        self.assertEqual(self.workspace.files(), {"index.html": b"Own index"})
        self.transport.side_effect = self.collect
        media_assets(self.progress, self.workspace)
        self.assertEqual(database.session.query(WebsiteAsset).count(), 1)
        self.assertEqual(self.progress.state["stage"], "MEDIA_READY")
        self.assertEqual(self.workspace.files()["media/own.png"], self.content)

    def test_actual_explicit_source_change_replaces_old_cache_and_retains_base_until_valid_download(self):
        row = self.cache()
        identifier = row.id
        target = self.workspace.site / row.path
        target.parent.mkdir()
        target.write_bytes(self.content)
        replacement = {"path": row.path, "url": "https://own.example.invalid/next.png"}
        self.configure([replacement], ["index.html", row.path])
        self.transport.side_effect = MediaUnavailable("Own controlled remote failure")
        with self.assertRaises(MediaUnavailable):
            media_assets(self.progress, self.workspace)
        self.assertEqual(target.read_bytes(), self.content)
        self.assertIsNone(database.session.get(WebsiteAsset, identifier))
        self.remote_content = own_image((4, 5, 6))
        self.transport.side_effect = self.collect
        media_assets(self.progress, self.workspace)
        current = database.session.query(WebsiteAsset).one()
        self.assertNotEqual(current.id, identifier)
        self.assertEqual((current.source_url, current.content, target.read_bytes()), (replacement["url"], self.remote_content, self.remote_content))
