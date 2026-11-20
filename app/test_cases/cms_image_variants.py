from io import BytesIO
from types import SimpleNamespace
from unittest import TestCase

from PIL import Image

from app.source_image_locations import image_variant_key, larger_original_url
from app.source_image_urls import source_image_urls
from app.source_image_variants import preferred_source_images


class CmsImageVariantCases(TestCase):
    def test_named_thumbnail_candidates_keep_origin_language_and_separate_evidence(self):
        original = "https://own.example.invalid/products/1_MIC3000-fr.jpg"
        candidate = "https://own.example.invalid/products/3_MIC3000-fr.jpg"
        self.assertEqual(larger_original_url(original), candidate)
        self.assertEqual(larger_original_url(original.replace("1_", "2_")), candidate)
        source = {"pages": [{"media": [{"url": original, "kind": "img"}], "links": []}]}
        self.assertEqual(source_image_urls(source), [original, candidate])
        self.assertEqual(source_image_urls(source, variants=False), [original])
        self.assertNotEqual(image_variant_key(original), image_variant_key(candidate))
        for invalid in [
            candidate,
            original + "?lang=de",
            original + "#crop",
            original.replace("1_", "10_"),
            original.replace(".jpg", ".pdf"),
            original.replace("MIC3000-fr", ""),
            original.replace("1_", ""),
        ]:
            with self.subTest(invalid=invalid):
                self.assertIsNone(larger_original_url(invalid))

    def test_declared_cms_medium_images_resolve_larger_originals_without_changing_asset_mode_or_other_query_values(self):
        original = "https://own.example.invalid/nextshopcms/cmsimage.asp?id=3135&fkt=2"
        large = original + "&size=3"
        self.assertEqual(larger_original_url(original), large)
        self.assertEqual(image_variant_key(original), image_variant_key(large))
        self.assertIsNone(larger_original_url(large))
        for candidate in [original + "&fkt=2", original + "&size=2&size=1", original.replace("fkt=2", "fkt=4")]:
            with self.subTest(candidate=candidate):
                self.assertIsNone(larger_original_url(candidate))
        for candidate in [large.replace("3135", "3136"), large.replace("fkt=2", "fkt=3"), large + "&language=fr"]:
            with self.subTest(candidate=candidate):
                self.assertNotEqual(image_variant_key(original), image_variant_key(candidate))
        language = original + "&language=fr"
        self.assertEqual(larger_original_url(language), language + "&size=3")
        self.assertEqual(image_variant_key(language), image_variant_key(language + "&size=3"))

    def test_larger_cms_source_selection_keeps_original_aliases_and_rejects_incompatible_dimensions(self):
        original = "https://own.example.invalid/nextshopcms/cmsimage.asp?id=3135&fkt=2"
        assets = []
        for address, size in [(original, (450, 174)), (original + "&size=3", (1024, 395)), (original + "&size=1", (200, 200))]:
            output = BytesIO()
            Image.new("RGB", size, (40, 90, 120)).save(output, format="JPEG")
            assets.append(SimpleNamespace(source_url=address, content=output.getvalue(), content_type="image/jpeg"))
        selected, aliases = preferred_source_images(assets)
        self.assertEqual([entry.source_url for entry in selected], [assets[1].source_url, assets[2].source_url])
        self.assertEqual(aliases, {assets[1].source_url: [original]})
