from unittest.mock import patch

from app.database import database
from app.image_comparison import RestorationFidelityError
from app.image_quality_cache import selected_image, store_image_assessment
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.source_preservation import SourceFunctionUnavailable
from integration.portrait_marking_fixtures import PortraitMarkingCase


class PhotographicMarkingPreservationCases(PortraitMarkingCase):
    def read_photo_marking(self, images, prompt, schema):
        value = self.read_marking(images, prompt, schema)
        if "images" in value:
            for item in value["images"].values():
                item["kind"] = "PHOTO"
        else:
            self.assertIn("paper notices", prompt)
            self.assertIn("Never replace a whole room", prompt)
        return value

    def entry(self):
        return {"source_sha256": self.digest, "source_url": self.url, "content": self.content, "size": [167, 250], "panorama_restore": True}

    def test_photographic_marking_pixels_and_full_image_audit_are_preserved_in_own_sql_without_portrait_classification(self):
        with (
            patch("app.image_restoration.image_quality_call", return_value=self.generated) as generated,
            patch("app.image_restoration.compare_restoration", side_effect=RestorationFidelityError("Own invented paper text")),
            patch("app.restoration_markings.image_quality_call", side_effect=self.read_photo_marking),
            patch("app.restoration_markings.compare_restoration", return_value=True) as review,
        ):
            record = store_image_assessment(self.progress, self.customer.id, self.entry(), {"decision": "RESTORE", "kind": "PHOTO"})
        generated.assert_called_once()
        review.assert_called_once_with(self.content, record.content, portrait=False)
        self.assertEqual(selected_image(record, self.content)[1], record.content)
        self.assertEqual(record.assessment["kind"], "PHOTO")
        self.assertEqual(record.assessment["preservation"]["regions"], self.regions["regions"])
        record.assessment = {**record.assessment, "kind": "TECHNICAL"}
        with self.assertRaises(MediaUnavailable):
            selected_image(record, self.content)

    def test_copying_original_markings_does_not_override_failed_independent_photographic_fidelity(self):
        with (
            patch("app.image_restoration.image_quality_call", return_value=self.generated) as generated,
            patch("app.image_restoration.compare_restoration", side_effect=RestorationFidelityError("Own invented paper text")),
            patch("app.restoration_markings.image_quality_call", side_effect=self.read_photo_marking),
            patch("app.restoration_markings.compare_restoration", side_effect=RestorationFidelityError("Own changed room geometry")),
            self.assertRaisesRegex(SourceFunctionUnavailable, "Own changed room geometry"),
        ):
            store_image_assessment(self.progress, self.customer.id, self.entry(), {"decision": "RESTORE", "kind": "PHOTO"})
        self.assertEqual(generated.call_count, 2)
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 0)
