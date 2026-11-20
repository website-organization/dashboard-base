import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask
from PIL import Image

from app.agent_errors import CodexExecutionError
from app.agent_media import source_media_plan
from app.image_comparison import RestorationFidelityError, comparison_result
from app.image_quality_cache import selected_image
from app.image_quality_protocol import quality_result, quality_schema
from app.image_restoration import restore_source_image, restored_image
from app.media_process import MediaUnavailable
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
        with self.assertRaises(MediaUnavailable):
            selected_image(SimpleNamespace(assessment=technical["images"][digests[0]]), b"Own technical original")
        self.assertEqual(quality_schema(digests)["properties"]["images"]["required"], digests)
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

    def test_restoration_accepts_only_new_owned_png_and_an_explicit_safe_decline(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / ("a" * 36)
            folder.mkdir()
            path = folder / ("exec-" + "b" * 36 + ".png")
            started = time.time()
            Image.new("RGB", (1200, 600), (10, 20, 30)).save(path)
            result = {"image_path": str(path), "image_generated": True}
            self.assertEqual(restored_image(result, root, started, (200, 100)), path.read_bytes())
            self.assertIsNone(restored_image({"image_path": None, "image_generated": False}, root, started, (200, 100)))
            os.utime(path, (started - 20, started - 20))
            with self.assertRaises(CodexExecutionError):
                restored_image(result, root, started, (200, 100))
            Image.new("RGB", (1024, 1024)).save(path)
            with self.assertRaises(CodexExecutionError):
                restored_image(result, root, started, (200, 100))
            path.unlink()
            outside = root / "outside.png"
            Image.new("RGB", (1200, 600)).save(outside)
            path.symlink_to(outside)
            with self.assertRaises(CodexExecutionError):
                restored_image(result, root, started, (200, 100))
            with self.assertRaises(CodexExecutionError):
                restored_image({**result, "image_path": str(outside)}, root, started, (200, 100))

    def test_independent_comparison_requires_every_identity_content_composition_and_sharpness_judgment(self):
        valid = {"identity_preserved": True, "factual_content_preserved": True, "composition_preserved": True, "sharpness_improved": True}
        self.assertTrue(comparison_result(valid))
        for field in valid:
            self.assertFalse(comparison_result({**valid, field: False}))
            with self.assertRaises(CodexExecutionError):
                comparison_result({**valid, field: "true"})
        with self.assertRaises(CodexExecutionError):
            comparison_result({})

    def test_restorer_accepts_only_independently_verified_files_and_stops_after_two_rejections(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "generated_images" / ("a" * 36)
            folder.mkdir(parents=True)
            path = folder / ("exec-" + "b" * 36 + ".png")
            Image.new("RGB", (1200, 600)).save(path)
            application = Flask(__name__)
            application.config["CODEX_HOME"] = str(root)
            value = {"image_path": str(path), "image_generated": True}
            with application.app_context(), patch("app.image_restoration.image_quality_call", return_value=value) as generate:
                with patch("app.image_restoration.compare_restoration", side_effect=[False, True]) as compare:
                    self.assertEqual(restore_source_image(b"Own original", (200, 100)), path.read_bytes())
                    self.assertEqual((generate.call_count, compare.call_count), (2, 2))
                    self.assertEqual(generate.call_args.args[0], [b"Own original", path.read_bytes()])
                    self.assertIn("num_last_images_to_include=2", generate.call_args.args[1])
                    self.assertIn("second attached image is the REJECTED", generate.call_args.args[1])
                with patch("app.image_restoration.compare_restoration", return_value=False) as compare, self.assertRaises(MediaUnavailable):
                    restore_source_image(b"Own original", (200, 100))
                self.assertEqual(compare.call_count, 2)
                with (
                    patch("app.image_restoration.compare_restoration", side_effect=RestorationFidelityError("Own invented chest lettering")),
                    self.assertRaisesRegex(MediaUnavailable, "Own invented chest lettering"),
                ):
                    restore_source_image(b"Own original", (200, 100))
                self.assertIn("Own invented chest lettering", generate.call_args.args[1])
                Image.new("RGB", (1024, 1536)).save(path)
                with patch("app.image_restoration.compare_restoration", return_value=True) as compare:
                    self.assertEqual(restore_source_image(b"Own original", (167, 250), portrait=True), path.read_bytes())
                    compare.assert_called_once_with(b"Own original", path.read_bytes(), portrait=True)
                self.assertEqual(restored_image(value, root / "generated_images", time.time(), (167, 250)), path.read_bytes())
                Image.new("RGB", (1136, 1385)).save(path)
                for portrait in [True, False]:
                    with self.subTest(portrait=portrait), self.assertRaises(CodexExecutionError):
                        restored_image(value, root / "generated_images", time.time(), (167, 250), portrait=portrait)
