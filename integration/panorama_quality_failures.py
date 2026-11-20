import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.build_progress import BuildProgress
from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.panorama_quality_output import panorama_output_policy
from app.panorama_quality_readings import panorama_quality_policy
from app.source_function_inventory import inventory_digest
from app.source_panorama_media import prepare_panorama_media
from app.source_panorama_quality import prepare_panorama_quality
from app.source_preservation import SourceFunctionUnavailable
from integration.panorama_quality import PanoramaQualityCase


class PanoramaQualityFailureCases(PanoramaQualityCase):
    def test_old_generic_quality_cache_requires_new_room_context_readings_and_output_audit(self):
        self.prepare()
        with (
            patch("app.panorama_quality_readings.image_quality_call", side_effect=self.reading) as original,
            patch("app.panorama_quality_batch.image_quality_call", side_effect=self.reading) as output,
        ):
            prepare_panorama_quality(self.progress, self.workspace)
            for row in database.session.query(WebsiteImageQuality).all():
                if row.policy == panorama_quality_policy:
                    row.policy = 1008
                elif row.policy == panorama_output_policy:
                    row.policy = 1009
            database.session.commit()
            fresh = BuildProgress(self.payload)
            prepare_panorama_media(fresh, self.workspace)
            prepare_panorama_quality(fresh, self.workspace)
            self.assertEqual((original.call_count, output.call_count), (4, 2))
            self.assertEqual(fresh.state["panorama_quality"]["ready"], 6)
            self.assertEqual(database.session.query(WebsiteImageQuality).filter_by(policy=1008).count(), 1)
            self.assertEqual(database.session.query(WebsiteImageQuality).filter_by(policy=1009).count(), 1)

    def test_changed_persistent_source_readings_cannot_be_reused_or_silently_reclassified(self):
        self.prepare()
        digest = hashlib.sha256(self.remote_content).hexdigest()
        assessment = {"version": 1, "size": [100, 100], "readings": [{"decision": "KEEP", "kind": "PHOTO"}]}
        row = WebsiteImageQuality(
            customer_id=self.customer.id,
            source_sha256=digest,
            policy=panorama_quality_policy,
            assessment=assessment,
            sha256=inventory_digest(assessment),
        )
        database.session.add(row)
        database.session.commit()
        row.assessment = {**assessment, "size": [101, 101]}
        database.session.commit()
        with patch("app.panorama_quality_readings.image_quality_call") as model, self.assertRaises(MediaUnavailable):
            prepare_panorama_quality(self.progress, self.workspace)
        model.assert_not_called()

    def test_output_blur_remains_blocked_on_resume_and_changed_receipt_does_not_unlock_it(self):
        self.prepare()

        def blurry(images, prompt, schema):
            return {"images": dict.fromkeys(schema["properties"]["images"]["required"], {"decision": "RESTORE", "kind": "PHOTO"})}

        with (
            patch("app.panorama_quality_readings.image_quality_call", side_effect=self.reading) as original,
            patch("app.panorama_quality_batch.image_quality_call", side_effect=blurry) as output,
            patch("app.image_quality_cache.restore_source_image", side_effect=MediaUnavailable("Own still unverified restoration")),
        ):
            with self.assertRaises(SourceFunctionUnavailable):
                prepare_panorama_quality(self.progress, self.workspace)
            self.assertEqual((original.call_count, output.call_count), (2, 1))
            fresh = BuildProgress(self.payload)
            prepare_panorama_media(fresh, self.workspace)
            with self.assertRaises(SourceFunctionUnavailable):
                prepare_panorama_quality(fresh, self.workspace)
            self.assertEqual((original.call_count, output.call_count), (2, 1))
            row = database.session.query(WebsiteImageQuality).filter_by(policy=panorama_output_policy).one()
            row.assessment = {**row.assessment, "quality": {"decision": "KEEP", "kind": "PHOTO"}}
            database.session.commit()
            with self.assertRaises(SourceFunctionUnavailable):
                prepare_panorama_quality(fresh, self.workspace)
            self.assertEqual(fresh.state["panorama_quality"]["blocked"], 6)

    def test_restoration_fidelity_failure_is_reported_once_per_original_in_the_panorama_step(self):
        self.prepare()
        digest = hashlib.sha256(self.remote_content).hexdigest()
        reading = {"images": {digest: {"decision": "RESTORE", "kind": "PHOTO"}}}
        with (
            patch("app.panorama_quality_readings.image_quality_call", return_value=reading),
            patch("app.image_quality_cache.restore_source_image", side_effect=MediaUnavailable("Own invented paper text")) as restore,
            patch("app.panorama_quality_batch.image_quality_call") as output,
            self.assertRaises(SourceFunctionUnavailable),
        ):
            prepare_panorama_quality(self.progress, self.workspace)
        restore.assert_called_once()
        output.assert_not_called()
        self.assertEqual(self.progress.state["source_review_step"], "panorama_quality")
        self.assertTrue(all("Own invented paper text" in item["reason"] for item in self.progress.state["panorama_quality"]["items"]))

    def test_non_square_restoration_cannot_be_stretched_into_a_cube_face(self):
        self.prepare()
        digest = hashlib.sha256(self.remote_content).hexdigest()
        reading = {"images": {digest: {"decision": "RESTORE", "kind": "PHOTO"}}}
        output = BytesIO()
        Image.new("RGB", (1024, 1000), (20, 90, 160)).save(output, format="PNG")
        with (
            patch("app.panorama_quality_readings.image_quality_call", return_value=reading),
            patch("app.image_quality_cache.restore_source_image", return_value=output.getvalue()) as restore,
            patch("app.panorama_quality_batch.image_quality_call") as audit,
            self.assertRaises(SourceFunctionUnavailable),
        ):
            prepare_panorama_quality(self.progress, self.workspace)
        restore.assert_called_once()
        audit.assert_not_called()
        self.assertEqual(self.progress.state["panorama_quality"]["ready"], 0)
        self.assertTrue(all("quadratische" in item["reason"] for item in self.progress.state["panorama_quality"]["items"]))
