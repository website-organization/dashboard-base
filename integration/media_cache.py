from app.agent_context import AgentRequestError
from app.agent_files import AgentFileError
from app.build_progress import JobLeaseLost
from app.database import database
from app.media_cache import cached_resource_bindings, media_assets, restore_cached_media
from app.media_process import MediaUnavailable
from app.models import Job, Target, WebsiteAsset, WebsiteBuild
from app.website_validation import SiteValidationError
from integration.fixtures import approved_customer
from integration.media_cache_fixtures import MediaCacheCase, own_image


class ActualMediaCacheCases(MediaCacheCase):
    def test_actual_verified_media_is_cached_once_and_reused_with_exact_workspace_bytes(self):
        self.assertEqual(media_assets(self.progress, self.workspace), {"media": "PASSED", "media_files": 1})
        row = database.session.query(WebsiteAsset).one()
        self.assertEqual((row.source_url, row.content_type, row.content), (self.url, "image/png", self.content))
        self.assertEqual(cached_resource_bindings(self.progress), [{"path": row.path, "url": self.url, "sha256": row.sha256}])
        self.assertEqual(self.workspace.files()["media/own.png"], self.content)
        self.assertEqual(self.progress.state["stage"], "MEDIA_READY")
        self.assertEqual(self.build.review["media_plan"], self.plan)
        self.assertEqual(media_assets(self.progress, self.workspace)["media_files"], 1)
        self.transport.assert_called_once_with(self.url)
        self.assertEqual(database.session.query(WebsiteAsset).one().id, row.id)

    def test_actual_corrupt_cache_is_restored_only_when_original_and_processed_hash_still_match(self):
        row = self.cache()
        original = (row.id, row.sha256, row.source_sha256)
        row.content = b"Own corrupt cache"
        database.session.commit()
        fresh = self.fresh_workspace()
        restore_cached_media(self.progress, fresh)
        self.assertEqual(fresh.files(), {"index.html": b"Own index"})
        self.transport.assert_not_called()
        media_assets(self.progress, fresh)
        self.assertEqual((row.id, row.sha256, row.source_sha256), original)
        self.assertEqual((row.content, fresh.files()["media/own.png"]), (self.content, self.content))
        self.transport.assert_called_once_with(self.url)

    def test_actual_changed_original_or_processed_media_never_overwrites_pinned_cache(self):
        row = self.cache()
        expected = (row.sha256, row.source_sha256)
        row.content = b"Own corrupt cache"
        database.session.commit()
        for changed in ["processed", "original"]:
            self.remote_content = own_image((4, 5, 6)) if changed == "processed" else self.content
            self.source_hash_override = "f" * 64 if changed == "original" else None
            fresh = self.fresh_workspace()
            with self.subTest(changed=changed), self.assertRaises(MediaUnavailable):
                media_assets(self.progress, fresh)
            self.assertEqual((row.sha256, row.source_sha256, row.content), (*expected, b"Own corrupt cache"))
            self.assertEqual(fresh.files(), {"index.html": b"Own index"})

    def test_actual_missing_cache_content_cannot_be_reported_as_success_or_silently_refetched(self):
        row = self.cache()
        row.content = None
        database.session.commit()
        with self.assertRaises(MediaUnavailable):
            media_assets(self.progress, self.workspace)
        self.transport.assert_not_called()
        self.assertNotIn("media/own.png", self.workspace.files())

    def test_actual_unused_cache_cleanup_preserves_base_files_and_foreign_build(self):
        self.cache("media/obsolete.png")
        self.cache("media/base.png")
        base = self.workspace.site / "media/base.png"
        base.parent.mkdir()
        base.write_bytes(self.content)
        obsolete = self.workspace.site / "media/obsolete.png"
        obsolete.write_bytes(self.content)
        other = approved_customer(2)
        other_build = database.session.query(WebsiteBuild).filter_by(customer_id=other.id).one()
        foreign = self.cache("foreign.png", build_id=other_build.id)
        self.configure(self.plan, ["index.html", "media/base.png"])
        media_assets(self.progress, self.workspace)
        self.assertFalse(obsolete.exists())
        self.assertEqual(base.read_bytes(), self.content)
        self.assertIsNotNone(database.session.get(WebsiteAsset, foreign.id))
        self.assertEqual(database.session.query(WebsiteAsset).filter_by(build_id=self.build.id).one().path, "media/own.png")

    def test_actual_extension_mismatch_fails_before_persistence_but_jpeg_alias_is_accepted(self):
        self.remote_content, self.remote_type = own_image(format="JPEG"), "image/jpeg"
        with self.assertRaises(SiteValidationError) as failure:
            media_assets(self.progress, self.workspace)
        self.assertEqual(failure.exception.feedback["issues"][0]["code"], "media-extension-mismatch")
        self.assertEqual(database.session.query(WebsiteAsset).count(), 0)
        self.assertEqual(self.workspace.files(), {"index.html": b"Own index"})
        self.configure([{"path": "media/own.jpeg", "url": self.url}])
        media_assets(self.progress, self.workspace)
        self.assertEqual(self.workspace.files()["media/own.jpeg"], self.remote_content)

    def test_actual_restoration_ignores_unselected_corrupt_missing_and_foreign_cache_entries(self):
        selected = self.cache()
        self.cache("unselected.png")
        other = approved_customer(2)
        other_build = database.session.query(WebsiteBuild).filter_by(customer_id=other.id).one()
        self.cache(content=own_image((4, 5, 6)), build_id=other_build.id)
        restore_cached_media(self.progress, self.workspace)
        self.assertEqual(self.workspace.files()["media/own.png"], self.content)
        self.assertNotIn("unselected.png", self.workspace.files())
        for content in [None, b"Own corrupt cache"]:
            selected.content = content
            database.session.commit()
            fresh = self.fresh_workspace()
            with self.subTest(missing=content is None):
                restore_cached_media(self.progress, fresh)
                self.assertEqual(fresh.files(), {"index.html": b"Own index"})
        self.transport.assert_not_called()

    def test_actual_lost_lease_or_revoked_consent_prevents_cache_cleanup_and_download(self):
        row = self.cache("obsolete.png")
        target = self.workspace.site / "obsolete.png"
        target.write_bytes(self.content)
        job = database.session.get(Job, self.job_id)
        original = job.lease_token
        job.lease_token = "f" * 32
        database.session.commit()
        with self.assertRaises(JobLeaseLost):
            media_assets(self.progress, self.workspace)
        job.lease_token = original
        database.session.get(Target, self.customer.target_id).email_approved = False
        database.session.commit()
        with self.assertRaises(AgentRequestError):
            media_assets(self.progress, self.workspace)
        self.assertEqual(target.read_bytes(), self.content)
        self.assertIsNotNone(database.session.get(WebsiteAsset, row.id))
        self.transport.assert_not_called()

    def test_actual_invalid_stored_asset_path_never_unlinks_outside_customer_workspace(self):
        foreign = self.workspace.site.parent / "foreign.png"
        foreign.write_bytes(self.content)
        row = self.cache("../foreign.png")
        with self.assertRaises(AgentFileError):
            media_assets(self.progress, self.workspace)
        self.assertEqual(foreign.read_bytes(), self.content)
        self.assertIsNotNone(database.session.get(WebsiteAsset, row.id))
        self.transport.assert_not_called()
