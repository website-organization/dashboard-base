import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from PIL import Image

from app.agent_errors import CodexExecutionError
from app.agent_media import source_media_plan
from app.image_quality_protocol import quality_result
from app.source_image_locations import larger_original_url
from app.source_image_variants import image_variant_key, preferred_source_images
from app.source_linked_images import linked_source_images


class ImageQualityCases(unittest.TestCase):
    def test_original_variants_use_only_declared_image_links_with_same_identity_type_and_aspect(self):
        root = "https://own.example.invalid/nextshopcms/cmsimage.asp?id=3263&size="
        urls = [root + size for size in ["1", "2", "3"]]
        source = {"pages": [{"links": [{"url": urls[2]}, {"url": "https://own.example.invalid/file.pdf"}]}]}
        self.assertEqual(linked_source_images(source, urls[:1]), [urls[2]])
        self.assertEqual(image_variant_key(urls[0]), image_variant_key(urls[2]))
        self.assertEqual(image_variant_key(root + "4"), image_variant_key(urls[2]))
        self.assertNotEqual(image_variant_key(urls[0]), image_variant_key(urls[2].replace("3263", "3264")))
        self.assertNotEqual(image_variant_key(urls[0]), image_variant_key(urls[2] + "&fkt=2"))
        self.assertEqual(image_variant_key(urls[0] + "&size=3"), urls[0] + "&size=3")
        self.assertEqual(larger_original_url(urls[0]), urls[2])
        self.assertEqual(larger_original_url(root + "4"), urls[2])
        self.assertIsNone(larger_original_url(urls[0].replace("size=1", "size=1&size=2")))
        self.assertIsNone(larger_original_url(urls[2]))
        original = {"pages": [{"media": [{"url": urls[0]}]}]}
        plan = [{"path": "assets/original.png", "url": urls[2]}]
        self.assertEqual(source_media_plan(plan, original, {"files": [], "delete": []}), plan)
        with TemporaryDirectory() as directory:
            assets = []
            for index, size in enumerate([(301, 166), (400, 400), (1280, 708)]):
                path = Path(directory) / f"{index}.png"
                Image.new("RGB", size).save(path)
                assets.append(SimpleNamespace(source_url=urls[index], content=path.read_bytes(), content_type="image/png"))
            selected, aliases = preferred_source_images(assets)
            self.assertEqual([asset.source_url for asset in selected], [urls[2], urls[1]])
            self.assertEqual(aliases, {urls[2]: [urls[0]]})

    def test_quality_decisions_bind_exact_sources_and_protect_technical_originals(self):
        digests = ["a" * 64, "b" * 64]
        images = {digests[0]: {"decision": "RESTORE", "kind": "PHOTO"}, digests[1]: {"decision": "NATIVE_SIZE", "kind": "TECHNICAL"}}
        self.assertEqual(quality_result({"images": images}, digests), list(images.values()))
        portrait = {"images": {digests[0]: {"decision": "RESTORE", "kind": "PORTRAIT"}}}
        self.assertEqual(quality_result(portrait, [digests[0]])[0]["kind"], "PORTRAIT")
        technical = {"images": {digests[0]: {"decision": "AUTHENTIC_REQUIRED", "kind": "TECHNICAL"}}}
        self.assertEqual(quality_result(technical, [digests[0]])[0]["decision"], "AUTHENTIC_REQUIRED")
        for invalid in [
            {},
            {"images": []},
            {"images": {digests[0]: images[digests[0]]}},
            {"images": {**images, "c" * 64: images[digests[0]]}},
            {"images": {**images, digests[1]: {"decision": "RESTORE", "kind": "TECHNICAL"}}},
            {"images": {**images, digests[1]: {"decision": "AUTHENTIC_REQUIRED", "kind": "PHOTO"}}},
            {"images": {**images, digests[1]: {"decision": [], "kind": "PHOTO"}}},
            {"images": {**images, digests[1]: {"decision": "KEEP", "kind": "OTHER", "extra": True}}},
        ]:
            with self.subTest(value=invalid), self.assertRaises(CodexExecutionError):
                quality_result(invalid, digests)
