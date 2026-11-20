import hashlib
from unittest.mock import patch

from app.database import database
from app.image_quality_cache import assess_images, image_quality_policy
from app.models import WebsiteImageQuality
from app.source_image_locations import larger_original_url
from app.source_image_named_variants import prepare_named_image_variants
from app.source_image_variants import preferred_source_images
from app.source_media_preparation import cached_source_images, prepare_source_media
from app.source_original_display import bounded_original_digests, original_display_receipts
from app.source_preservation import SourceFunctionUnavailable
from integration.image_quality import own_quality_image
from integration.original_display_fixture import OriginalDisplayCase


def measured_original_survives_larger_candidate(case):
    larger = larger_original_url(case.url)
    content = own_quality_image((1280, 640))
    digest = hashlib.sha256(content).hexdigest()
    case.cache(path="assets/original-larger.png", url=larger, content=content)
    record = WebsiteImageQuality(
        customer_id=case.customer.id,
        source_sha256=digest,
        policy=image_quality_policy,
        assessment={"decision": "AUTHENTIC_REQUIRED", "kind": "TECHNICAL"},
    )
    database.session.add(record)
    database.session.commit()
    with patch("app.image_quality_cache.image_quality_call") as quality, patch("app.source_image_named_variants.assess_variant_record") as variants:
        prepare_source_media(case.progress, case.workspace)
        entry = case.progress.state["media_library"][0]
        case.assertEqual(len(case.progress.state["media_library"]), 1)
        case.assertEqual((entry["url"], entry["quality"], entry["sha256"]), (case.url, "ORIGINAL_SIZE", case.digest))
        case.assertEqual(case.workspace.files()[entry["path"]], case.content)
        case.assertEqual(record.assessment["decision"], "AUTHENTIC_REQUIRED")
        fresh = case.fresh_workspace()
        prepare_source_media(case.progress, fresh)
        case.assertEqual(fresh.files()[entry["path"]], case.content)
        assets = cached_source_images(case.progress)
        receipts = original_display_receipts(case.progress, assets)
        selected, aliases = preferred_source_images(assets, receipts)
        selected, _ = prepare_named_image_variants(case.progress, selected, aliases, [case.url, larger], receipts)
        case.assertEqual({asset.source_url for asset in selected}, {case.url, larger})
        images = [
            {"source_url": asset.source_url, "source_sha256": asset.source_sha256, "content": asset.content, "size": (160, 80)} for asset in selected
        ]
        with case.assertRaises(SourceFunctionUnavailable):
            assess_images(case.progress, images, bounded_original_digests(images, receipts))
        quality.assert_not_called()
        variants.assert_not_called()


class MeasuredQueryImageCases(OriginalDisplayCase):
    original_image_address = "https://own.example.invalid/cmsimage.asp?id=3010&size=2"

    def test_measured_query_original_is_not_replaced_by_an_unmeasured_guessed_larger_response(self):
        measured_original_survives_larger_candidate(self)


class MeasuredNamedImageCases(OriginalDisplayCase):
    original_image_address = "https://own.example.invalid/1_original-product.png"

    def test_measured_named_original_avoids_unneeded_comparisons_without_dropping_required_image_links(self):
        measured_original_survives_larger_candidate(self)


class MeasuredRestoredImageCases(OriginalDisplayCase):
    def test_unenlarged_original_preserves_a_separate_cached_restoration_for_future_use_without_choosing_it(self):
        content = own_quality_image((1280, 640))
        record = WebsiteImageQuality(
            customer_id=self.customer.id,
            source_sha256=self.digest,
            policy=image_quality_policy,
            assessment={"decision": "RESTORE", "kind": "PHOTO"},
            content=content,
            sha256=hashlib.sha256(content).hexdigest(),
        )
        database.session.add(record)
        database.session.commit()
        with patch("app.image_quality_cache.image_quality_call") as quality:
            prepare_source_media(self.progress, self.workspace)
            quality.assert_not_called()
        entry = self.progress.state["media_library"][0]
        self.assertEqual((entry["quality"], entry["sha256"]), ("ORIGINAL_SIZE", self.digest))
        self.assertEqual(self.workspace.files()[entry["path"]], self.content)
        self.assertEqual(database.session.get(WebsiteImageQuality, (self.customer.id, self.digest, image_quality_policy)).content, content)
