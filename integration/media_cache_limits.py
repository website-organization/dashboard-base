from unittest.mock import patch

from sqlalchemy import func, select

from app.database import database
from app.media_cache import media_assets
from app.media_formats import verified_media
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset, WebsiteBuild
from integration.fixtures import approved_customer
from integration.media_cache_fixtures import MediaCacheCase


class ActualMediaCacheLimitCases(MediaCacheCase):
    @patch("app.media_cache.maximum_website_bytes", 50 * 1024 * 1024)
    def test_actual_fifty_mebibyte_cache_budget_counts_current_build_only_and_never_inserts_overflow(self):
        entries = [{"path": f"media/own-{index}.png", "url": f"https://own.example.invalid/{index}.png"} for index in range(4)]
        rows = []
        for entry, size in zip(entries[:3], [20, 20, 10], strict=True):
            content = self.content + b"\0" * (size * 1024 * 1024 - len(self.content))
            self.assertEqual(verified_media("image/png", content)[2], content)
            rows.append(self.cache(entry["path"], entry["url"], content))
        self.configure(entries)
        measured = database.session.scalar(select(func.sum(func.octet_length(WebsiteAsset.content))).where(WebsiteAsset.build_id == self.build.id))
        self.assertEqual(measured, 50 * 1024 * 1024)
        with self.assertRaisesRegex(MediaUnavailable, "Zwischenspeicher"):
            media_assets(self.progress, self.workspace)
        self.assertEqual(database.session.query(WebsiteAsset).count(), 3)
        self.assertEqual(self.workspace.files(), {"index.html": b"Own index"})
        self.assertEqual(self.progress.state["stage"], "GENERATED")
        other = approved_customer(2)
        other_build = database.session.query(WebsiteBuild).filter_by(customer_id=other.id).one()
        for row in rows:
            row.build_id = other_build.id
        database.session.commit()
        self.configure([entries[-1]])
        media_assets(self.progress, self.workspace)
        self.assertEqual(database.session.query(WebsiteAsset).filter_by(build_id=self.build.id).count(), 1)
        self.assertEqual(database.session.query(WebsiteAsset).filter_by(build_id=other_build.id).count(), 3)
        self.assertEqual(self.workspace.files()[entries[-1]["path"]], self.content)
