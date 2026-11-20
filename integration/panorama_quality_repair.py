from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.source_panorama_media import prepare_panorama_media
from app.source_panorama_quality import prepare_panorama_quality
from app.source_preservation import SourceFunctionUnavailable
from integration.panorama_quality import PanoramaQualityCase


class PanoramaOutputRepairCases(PanoramaQualityCase):
    def candidate(self):
        stream = BytesIO()
        Image.new("RGB", (1024, 1024), (20, 90, 160)).save(stream, format="PNG")
        return stream.getvalue()

    def blurry(self, images, prompt, schema):
        return {"images": dict.fromkeys(schema["properties"]["images"]["required"], {"decision": "RESTORE", "kind": "PHOTO"})}

    def test_blurry_projected_output_triggers_one_verified_restoration_and_reuses_it_after_resume(self):
        self.prepare()
        calls = []

        def review(images, prompt, schema):
            calls.append(images)
            return self.blurry(images, prompt, schema) if len(calls) == 1 else self.reading(images, prompt, schema)

        with (
            patch("app.panorama_quality_readings.image_quality_call", side_effect=self.reading) as originals,
            patch("app.panorama_quality_batch.image_quality_call", side_effect=review) as output,
            patch("app.image_quality_cache.restore_source_image", return_value=self.candidate()) as restore,
        ):
            prepare_panorama_quality(self.progress, self.workspace)
            self.assertEqual(self.progress.state["panorama_quality"]["ready"], 6)
            self.assertEqual((originals.call_count, output.call_count, restore.call_count), (2, 2, 1))
            self.assertNotIn("response", self.progress.state)
            self.progress.save("GENERATED", response=self.response)
            prepare_panorama_media(self.progress, self.workspace)
            prepare_panorama_quality(self.progress, self.workspace)
            self.assertEqual((originals.call_count, output.call_count, restore.call_count), (2, 2, 1))
            self.assertIn("response", self.progress.state)

    def test_failed_restored_output_stays_blocked_without_another_generation_loop(self):
        self.prepare()
        with (
            patch("app.panorama_quality_readings.image_quality_call", side_effect=self.reading),
            patch("app.panorama_quality_batch.image_quality_call", side_effect=self.blurry) as output,
            patch("app.image_quality_cache.restore_source_image", return_value=self.candidate()) as restore,
        ):
            with self.assertRaises(SourceFunctionUnavailable):
                prepare_panorama_quality(self.progress, self.workspace)
            self.assertEqual((output.call_count, restore.call_count), (2, 1))
            self.assertEqual(self.progress.state["panorama_quality"]["blocked"], 6)
            prepare_panorama_media(self.progress, self.workspace)
            with self.assertRaises(SourceFunctionUnavailable):
                prepare_panorama_quality(self.progress, self.workspace)
            self.assertEqual((output.call_count, restore.call_count), (2, 1))

    def test_technical_original_is_not_generatively_replaced_by_a_photographic_output_recommendation(self):
        self.prepare()

        def technical(images, prompt, schema):
            return {"images": dict.fromkeys(schema["properties"]["images"]["required"], {"decision": "KEEP", "kind": "TECHNICAL"})}

        with (
            patch("app.panorama_quality_readings.image_quality_call", side_effect=technical),
            patch("app.panorama_quality_batch.image_quality_call", side_effect=self.blurry),
            patch("app.image_quality_cache.restore_source_image") as restore,
            self.assertRaises(SourceFunctionUnavailable),
        ):
            prepare_panorama_quality(self.progress, self.workspace)
        restore.assert_not_called()
        self.assertEqual(self.progress.state["panorama_quality"]["blocked"], 6)

    def test_output_authentic_technical_requirement_stays_visible_without_generic_photographic_restoration(self):
        self.prepare()

        def authentic(images, prompt, schema):
            return {"images": dict.fromkeys(schema["properties"]["images"]["required"], {"decision": "AUTHENTIC_REQUIRED", "kind": "TECHNICAL"})}

        with (
            patch("app.panorama_quality_readings.image_quality_call", side_effect=self.reading),
            patch("app.panorama_quality_batch.image_quality_call", side_effect=authentic),
            patch("app.image_quality_cache.restore_source_image") as restore,
            self.assertRaises(SourceFunctionUnavailable),
        ):
            prepare_panorama_quality(self.progress, self.workspace)
        restore.assert_not_called()
        self.assertTrue(all("authentische Originalreferenz" in item["reason"] for item in self.progress.state["panorama_quality"]["items"]))
