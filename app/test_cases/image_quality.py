import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from app.agent_errors import CodexExecutionError
from app.image_quality_protocol import quality_result, quality_schema
from app.image_restoration import restored_image


class ImageQualityCases(unittest.TestCase):
    def test_quality_decisions_bind_exact_sources_and_protect_technical_originals(self):
        digests = ["a" * 64, "b" * 64]
        images = {digests[0]: {"decision": "RESTORE", "kind": "PHOTO"}, digests[1]: {"decision": "NATIVE_SIZE", "kind": "TECHNICAL"}}
        self.assertEqual(quality_result({"images": images}, digests), list(images.values()))
        self.assertEqual(quality_schema(digests)["properties"]["images"]["required"], digests)
        for invalid in [
            {},
            {"images": []},
            {"images": {digests[0]: images[digests[0]]}},
            {"images": {**images, "c" * 64: images[digests[0]]}},
            {"images": {**images, digests[1]: {"decision": "RESTORE", "kind": "TECHNICAL"}}},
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
            result = {"image_path": str(path), "invariants_preserved": True}
            self.assertEqual(restored_image(result, root, started, (200, 100)), path.read_bytes())
            self.assertIsNone(restored_image({"image_path": None, "invariants_preserved": False}, root, started, (200, 100)))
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
