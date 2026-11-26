import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.build_progress import BuildProgress
from app.database import database
from app.job_build_progress import job_build_progress
from app.models import Job, WebsiteImageQuality
from app.panorama_quality_readings import panorama_quality_policy
from app.source_function_inventory import inventory_digest
from app.source_panorama_media import prepare_panorama_media
from app.source_panorama_quality import prepare_panorama_quality
from app.source_preservation import SourceFunctionUnavailable
from integration import source_panorama_media
from integration.media_cache_fixtures import MediaCacheCase


class PanoramaQualityCase(MediaCacheCase):
    def prepare(self):
        source_panorama_media.ActualPanoramaMediaCases.prepare(self)
        prepare_panorama_media(self.progress, self.workspace)

    def reading(self, images, prompt, schema):
        return {"images": dict.fromkeys(schema["properties"]["images"]["required"], {"decision": "KEEP", "kind": "PHOTO"})}


class PanoramaQualityCases(PanoramaQualityCase):
    def test_original_and_output_readings_are_deduplicated_and_resume_without_model_or_network_calls(self):
        self.prepare()
        with (
            patch("app.panorama_quality_readings.image_quality_call", side_effect=self.reading) as original,
            patch("app.panorama_quality_batch.image_quality_call", side_effect=self.reading) as output,
        ):
            prepare_panorama_quality(self.progress, self.workspace)
            self.assertEqual((original.call_count, output.call_count), (2, 1))
            self.assertEqual(self.progress.state["panorama_quality"]["ready"], 6)
            self.assertIn("response", self.progress.state)
            before = self.transport.call_count
            fresh = BuildProgress(self.payload)
            workspace = self.fresh_workspace()
            prepare_panorama_media(fresh, workspace)
            with patch("app.source_panorama_quality.panorama_output", side_effect=AssertionError("Valid output must be retained")):
                prepare_panorama_quality(fresh, workspace)
            self.assertTrue(fresh.state["panorama_quality"]["reused"])
            self.assertEqual((original.call_count, output.call_count, self.transport.call_count), (2, 1, before))
            self.assertEqual(fresh.state["stage"], "PANO_QUALITY_READY")
            step = next(
                item for item in job_build_progress(database.session.get(Job, self.job_id), self.build)["steps"] if item["id"] == "panorama_quality"
            )
            self.assertEqual((step["status"], step["completed"], step["total"]), ("PASSED", 6, 6))

    def test_interrupted_second_reading_preserves_first_independent_result_for_resume(self):
        self.prepare()
        with (
            patch(
                "app.panorama_quality_readings.image_quality_call",
                side_effect=[
                    self.reading(None, None, {"properties": {"images": {"required": [hashlib.sha256(self.remote_content).hexdigest()]}}}),
                    RuntimeError("Own interrupted model"),
                ],
            ),
            self.assertRaisesRegex(RuntimeError, "Own interrupted"),
        ):
            prepare_panorama_quality(self.progress, self.workspace)
        cached = database.session.query(WebsiteImageQuality).filter_by(policy=panorama_quality_policy).one()
        self.assertEqual(len(cached.assessment["readings"]), 1)
        with (
            patch("app.panorama_quality_readings.image_quality_call", side_effect=self.reading) as original,
            patch("app.panorama_quality_batch.image_quality_call", side_effect=self.reading),
        ):
            prepare_panorama_quality(BuildProgress(self.payload), self.workspace)
        original.assert_called_once()

    def test_failed_technical_readings_remain_visible_with_every_face_and_no_generated_replacement(self):
        self.prepare()
        digest = hashlib.sha256(self.remote_content).hexdigest()
        value = {"images": {digest: {"decision": "AUTHENTIC_REQUIRED", "kind": "TECHNICAL"}}}
        with (
            patch("app.panorama_quality_readings.image_quality_call", return_value=value),
            patch("app.image_quality_cache.restore_source_image") as restore,
            patch("app.panorama_quality_batch.image_quality_call") as output,
            self.assertRaises(SourceFunctionUnavailable),
        ):
            prepare_panorama_quality(self.progress, self.workspace)
        restore.assert_not_called()
        output.assert_not_called()
        fresh = BuildProgress(self.payload)
        self.assertEqual((fresh.state["panorama_quality"]["reviewed"], fresh.state["panorama_quality"]["blocked"]), (6, 6))
        self.assertTrue(all(item["reason"] for item in fresh.state["panorama_quality"]["items"]))
        step = next(
            item for item in job_build_progress(database.session.get(Job, self.job_id), self.build)["steps"] if item["id"] == "panorama_quality"
        )
        self.assertEqual(step["status"], "BLOCKED")

    def test_restored_square_is_projected_verified_and_invalidates_only_changed_saved_generation(self):
        self.prepare()
        digest = hashlib.sha256(self.remote_content).hexdigest()
        value = {"images": {digest: {"decision": "RESTORE", "kind": "PHOTO"}}}
        image = BytesIO()
        Image.new("RGB", (1024, 1024), (20, 90, 160)).save(image, format="PNG")
        with (
            patch("app.panorama_quality_readings.image_quality_call", return_value=value),
            patch("app.image_quality_cache.restore_source_image", return_value=image.getvalue()) as restore,
            patch("app.panorama_quality_batch.image_quality_call", side_effect=self.reading) as output,
        ):
            prepare_panorama_quality(self.progress, self.workspace)
            restore.assert_called_once()
            output.assert_called_once()
            self.assertNotIn("response", BuildProgress(self.payload).state)
            self.assertEqual({item["width"] for item in self.progress.state["media_library"]}, {819})
            self.progress.save("GENERATED", response=self.response)
            prepare_panorama_media(self.progress, self.workspace)
            prepare_panorama_quality(self.progress, self.workspace)
            self.assertIn("response", self.progress.state)
            restore.assert_called_once()
            output.assert_called_once()
        record = database.session.query(WebsiteImageQuality).filter_by(policy=panorama_quality_policy).one()
        self.assertEqual(record.assessment["readings"], [value["images"][digest]] * 2)
        self.assertEqual(record.sha256, inventory_digest(record.assessment))
