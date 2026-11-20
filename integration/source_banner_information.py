import hashlib
from unittest.mock import patch

from app.database import database
from app.image_quality_cache import image_quality_policy
from app.models import WebsiteImageQuality
from app.source_image_information import source_information_policy
from app.source_media_preparation import prepare_source_media
from app.source_preservation import SourceFunctionUnavailable
from integration.image_quality import own_quality_image
from integration.media_cache_fixtures import MediaCacheCase


class BannerInformationCases(MediaCacheCase):
    def configure_banner(self):
        self.content = self.remote_content = own_quality_image((180, 90))
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.progress.state.pop("response")
        self.progress.save("SOURCE_READY", source={"pages": [{"media": [{"url": self.url, "kind": "img"}]}]}, media_plan=[])
        self.classification = {"images": {self.digest: {"kind": "BANNER", "decision": "RESTORE"}}}
        boundary = patch("app.source_image_recovery.collect_public_media", new=self.transport)
        boundary.start()
        self.addCleanup(boundary.stop)

    def test_confirmed_literal_banner_uses_html_information_and_reuses_it_after_preparation_upgrade(self):
        self.configure_banner()
        facts = {"kind": "TEXT_GRAPHIC", "texts": ["Own company", "Fax: 12345"], "uncertain": False}
        with (
            patch("app.image_quality_cache.image_quality_call", return_value=self.classification) as quality,
            patch("app.source_image_information.image_quality_call", return_value={"images": {self.digest: facts}}) as reading,
            patch("app.image_quality_cache.restore_source_image") as restore,
        ):
            prepare_source_media(self.progress, self.workspace)
            entry = self.progress.state["media_library"][0]
            self.assertEqual(entry["quality"], "TEXT_GRAPHIC")
            self.assertEqual(entry["source_information"], {"source_sha256": self.digest, **facts})
            self.assertEqual(self.workspace.files()[entry["path"]], self.content)
            quality.assert_called_once()
            self.assertEqual(reading.call_count, 2)
            restore.assert_not_called()
            self.progress.save("SOURCE_READY", source_media_version=None)
            prepare_source_media(self.progress, self.fresh_workspace())
            quality.assert_called_once()
            self.assertEqual(reading.call_count, 2)
            restore.assert_not_called()

    def test_photo_banner_keeps_verified_restoration_path_without_claiming_unreadable_literal_facts(self):
        self.configure_banner()
        facts = {"kind": "VISUAL_CONTENT", "texts": [], "uncertain": True}
        restored = own_quality_image((1024, 512))
        with (
            patch("app.image_quality_cache.image_quality_call", return_value=self.classification),
            patch("app.source_image_information.image_quality_call", return_value={"images": {self.digest: facts}}) as reading,
            patch("app.image_quality_cache.restore_source_image", return_value=restored) as restore,
        ):
            prepare_source_media(self.progress, self.workspace)
            entry = self.progress.state["media_library"][0]
            self.assertEqual(entry["quality"], "RESTORE")
            self.assertNotIn("source_information", entry)
            self.assertEqual(self.workspace.files()[entry["path"]], restored)
            reading.assert_called_once()
            restore.assert_called_once_with(self.content, (180, 90))
            self.assertIsNone(database.session.get(WebsiteImageQuality, (self.customer.id, self.digest, source_information_policy)))
            self.progress.save("SOURCE_READY", source_media_version=None)
            prepare_source_media(self.progress, self.fresh_workspace())
            reading.assert_called_once()
            restore.assert_called_once()

    def test_existing_complete_visual_facts_are_forwarded_to_photo_restoration_without_new_readings(self):
        self.configure_banner()
        facts = {"kind": "VISUAL_CONTENT", "texts": ["Own visible heading"], "uncertain": False}
        database.session.add(
            WebsiteImageQuality(customer_id=self.customer.id, source_sha256=self.digest, policy=source_information_policy, assessment=facts)
        )
        database.session.commit()
        with (
            patch("app.image_quality_cache.image_quality_call", return_value=self.classification),
            patch("app.source_image_information.image_quality_call") as reading,
            patch("app.image_quality_cache.restore_source_image", return_value=own_quality_image((1024, 512))) as restore,
        ):
            prepare_source_media(self.progress, self.workspace)
            reading.assert_not_called()
            restore.assert_called_once_with(self.content, (180, 90), facts={"source_sha256": self.digest, **facts})

    def test_uncertain_literal_banner_remains_visible_for_review_without_generated_or_cached_approval(self):
        self.configure_banner()
        facts = {"kind": "TEXT_GRAPHIC", "texts": ["Unknown company"], "uncertain": True}
        with (
            patch("app.image_quality_cache.image_quality_call", return_value=self.classification),
            patch("app.source_image_information.image_quality_call", return_value={"images": {self.digest: facts}}),
            patch("app.image_quality_cache.restore_source_image") as restore,
            self.assertRaisesRegex(SourceFunctionUnavailable, "Original-Bildlesungen"),
        ):
            prepare_source_media(self.progress, self.workspace)
        restore.assert_not_called()
        self.assertEqual(self.progress.state["stage"], "SOURCE_REVIEW")
        self.assertEqual(self.progress.state["source_image_failure"]["source_sha256"], self.digest)
        self.assertIsNone(database.session.get(WebsiteImageQuality, (self.customer.id, self.digest, image_quality_policy)))
