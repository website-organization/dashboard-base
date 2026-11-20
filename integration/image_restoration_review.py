import hashlib
from unittest.mock import patch

from app.build_progress import BuildProgress
from app.database import database
from app.image_quality_cache import image_quality_policy
from app.job_build_progress import job_build_progress
from app.media_process import MediaUnavailable
from app.models import Job, WebsiteImageQuality
from app.source_media_preparation import prepare_source_media
from app.source_preservation import SourceFunctionUnavailable
from integration.image_quality import own_quality_image
from integration.media_cache_fixtures import MediaCacheCase


class ImageRestorationReviewCases(MediaCacheCase):
    def test_blurry_technical_original_blocks_with_a_persistent_reason_instead_of_reusing_legacy_native_approval(self):
        boundary = patch("app.source_image_recovery.collect_public_media", new=self.transport)
        boundary.start()
        self.addCleanup(boundary.stop)
        self.content = self.remote_content = own_quality_image((128, 256))
        digest = hashlib.sha256(self.content).hexdigest()
        self.progress.state.pop("response")
        self.progress.save(
            "SOURCE_READY",
            source={"pages": [{"media": [{"url": self.url, "kind": "img"}]}]},
            media_plan=[],
            source_media_version=image_quality_policy - 1,
            source_media_library_policy=5,
        )
        database.session.add(
            WebsiteImageQuality(
                customer_id=self.customer.id,
                source_sha256=digest,
                policy=image_quality_policy - 1,
                assessment={"decision": "NATIVE_SIZE", "kind": "TECHNICAL"},
            )
        )
        database.session.commit()
        assessment = {"images": {digest: {"decision": "AUTHENTIC_REQUIRED", "kind": "TECHNICAL"}}}
        with (
            patch("app.image_quality_cache.image_quality_call", return_value=assessment) as audit,
            patch("app.image_quality_cache.restore_source_image") as restore,
            self.assertRaisesRegex(SourceFunctionUnavailable, "nicht ausreichend scharf"),
        ):
            prepare_source_media(self.progress, self.workspace)
        audit.assert_called_once()
        restore.assert_not_called()
        fresh = BuildProgress(self.payload)
        self.assertEqual(fresh.state["stage"], "SOURCE_REVIEW")
        self.assertEqual(fresh.state["source_image_failure"]["source_sha256"], digest)
        self.assertIn("authentische", fresh.state["source_image_failure"]["reason"])
        self.assertNotEqual(fresh.state["source_media_version"], image_quality_policy)
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 2)
        with (
            patch("app.image_quality_cache.image_quality_call") as repeated_audit,
            self.assertRaisesRegex(SourceFunctionUnavailable, "nicht ausreichend scharf"),
        ):
            prepare_source_media(fresh, self.fresh_workspace())
        repeated_audit.assert_not_called()
        current = database.session.get(WebsiteImageQuality, (self.customer.id, digest, image_quality_policy))
        self.assertEqual(current.assessment, assessment["images"][digest])
        self.assertIsNone(current.content)

    def test_failed_fidelity_stays_bound_to_original_image_and_visible_job_step_until_verified_recovery(self):
        boundary = patch("app.source_image_recovery.collect_public_media", new=self.transport)
        boundary.start()
        self.addCleanup(boundary.stop)
        self.content = self.remote_content = own_quality_image((167, 250))
        digest = hashlib.sha256(self.content).hexdigest()
        self.progress.state.pop("response")
        self.progress.save("SOURCE_READY", source={"pages": [{"media": [{"url": self.url, "kind": "img"}]}]}, media_plan=[])
        assessment = {"images": {digest: {"decision": "RESTORE", "kind": "PORTRAIT"}}}
        with (
            patch("app.image_quality_cache.image_quality_call", return_value=assessment),
            patch("app.image_quality_cache.restore_source_image", side_effect=MediaUnavailable("Own fabricated shirt text")),
            self.assertRaisesRegex(SourceFunctionUnavailable, "Own fabricated shirt text"),
        ):
            prepare_source_media(self.progress, self.workspace)
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 0)
        fresh = BuildProgress(self.payload)
        failure = fresh.state["source_image_failure"]
        self.assertEqual((failure["source_url"], failure["source_sha256"], failure["original_size"]), (self.url, digest, [167, 250]))
        self.assertIn("Own fabricated shirt text", failure["reason"])
        self.assertTrue(failure["next_action"])
        self.assertNotIn("source_media_version", fresh.state)
        job = database.session.get(Job, self.job_id)
        step = next(entry for entry in job_build_progress(job, self.build)["steps"] if entry["id"] == "media_quality")
        self.assertEqual(step["status"], "BLOCKED")
        self.assertIn(self.url, step["reason"])
        self.assertIn("Own fabricated shirt text", step["reason"])
        assessment["images"][digest] = {"decision": "KEEP", "kind": "PORTRAIT"}
        with patch("app.image_quality_cache.image_quality_call", return_value=assessment):
            prepare_source_media(fresh, self.fresh_workspace())
        self.assertEqual(fresh.state["stage"], "SOURCE_MEDIA_READY")
        self.assertIsNone(fresh.state["source_image_failure"])
        self.assertIsNone(fresh.state["source_review"])
        self.assertIsNone(fresh.state["source_review_step"])
