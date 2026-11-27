import copy
import hashlib
from unittest.mock import patch

from app.build_progress import BuildProgress
from app.database import database
from app.image_quality_cache import image_quality_policy
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.source_function_inventory import inventory_digest
from app.source_media_preparation import cached_source_images, prepare_source_media
from app.source_media_scope import source_media_scope
from app.source_original_display import source_display_receipts
from integration.original_display_fixture import OriginalDisplayCase


class OriginalDisplayCases(OriginalDisplayCase):
    def negative(self):
        record = WebsiteImageQuality(
            customer_id=self.customer.id,
            source_sha256=self.digest,
            policy=image_quality_policy,
            assessment={"decision": "AUTHENTIC_REQUIRED", "kind": "TECHNICAL"},
        )
        database.session.add(record)
        database.session.commit()
        return record

    def test_measured_original_size_retains_negative_verdict_and_restarts_without_model_calls_or_changed_pixels(self):
        record = self.negative()
        with patch("app.image_quality_cli.image_quality_call") as model:
            prepare_source_media(self.progress, self.workspace)
            entry = self.progress.state["media_library"][0]
            self.assertEqual(entry["quality"], "ORIGINAL_SIZE")
            self.assertEqual(entry["original_display"]["pixels"], [160, 80])
            self.assertEqual(self.workspace.files()[entry["path"]], self.content)
            self.assertEqual(record.assessment["decision"], "AUTHENTIC_REQUIRED")
            actual = source_media_scope(self.progress.state, self.progress.state["source"]["pages"][0])
            self.assertEqual(actual, [{"sha256": self.digest, "native_width": 60, "native_height": 30}])
            resumed = BuildProgress({"build_id": self.build.id})
            fresh = self.fresh_workspace()
            prepare_source_media(resumed, fresh)
            self.assertEqual(fresh.files()[entry["path"]], self.content)
            model.assert_not_called()
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 1)

    def test_new_measured_original_needs_no_unbounded_sharpness_assessment(self):
        with patch("app.image_quality_cli.image_quality_call") as model:
            prepare_source_media(self.progress, self.workspace)
            model.assert_not_called()
        self.assertEqual(self.progress.state["media_library"][0]["quality"], "ORIGINAL_SIZE")
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 0)

    def test_missing_original_page_measurement_does_not_borrow_another_pages_image_limit(self):
        prepare_source_media(self.progress, self.workspace)
        review = copy.deepcopy(self.progress.state)
        review["source"]["pages"].append({**review["source"]["pages"][0], "url": self.document_url + "other"})
        entry = review["media_library"][0]
        entry["original_display"]["source_sha256"] = inventory_digest(review["source"])
        with self.assertRaisesRegex(ValueError, "Quellseite"):
            source_media_scope(review, review["source"]["pages"][1])

    def test_native_size_receipt_rejects_a_different_original_response_digest(self):
        assets = cached_source_images(self.progress)
        source_display_receipts(self.progress.state, self.catalogue, assets)
        asset = assets[0]
        asset.source_sha256 = hashlib.sha256(b"different original response").hexdigest()
        with self.assertRaisesRegex(MediaUnavailable, "Antwortbytes"):
            source_display_receipts(self.progress.state, self.catalogue, assets)

    def test_panorama_face_is_excluded_even_with_native_original_placement_and_corrupt_cached_bytes_stop_restart(self):
        assets = cached_source_images(self.progress)
        review, catalogue = copy.deepcopy(self.progress.state), copy.deepcopy(self.catalogue)
        review["source"]["pages"][0]["media"][0]["kind"] = "panorama-face"
        catalogue["source_sha256"] = inventory_digest(review["source"])
        review["original_catalogue"]["sha256"] = inventory_digest(catalogue)
        self.assertEqual(source_display_receipts(review, catalogue, assets), {})
        prepare_source_media(self.progress, self.workspace)
        assets[0].content = b"changed original bytes"
        database.session.commit()
        with self.assertRaisesRegex(MediaUnavailable, "Bildbytes"):
            source_display_receipts(self.progress.state, self.catalogue, assets)
