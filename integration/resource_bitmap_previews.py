import hashlib
from io import BytesIO
from unittest import TestCase

from PIL import Image

from app.resource_bitmap_frames import resource_bitmap_frames, resource_bitmap_groups, resource_bitmap_sheet


class ResourceBitmapPreviewCases(TestCase):
    def frames(self, size):
        output = BytesIO()
        Image.new("RGB", size, "green").save(output, format="PNG")
        content = output.getvalue()
        identity = {"url": "https://own.invalid/original.png", "resource_bytes": len(content), "resource_sha256": hashlib.sha256(content).hexdigest()}
        return content, resource_bitmap_frames(content, identity)

    def test_large_originals_keep_their_dimensions_and_pixels_with_a_bounded_overview_preview(self):
        for size in ((4592, 3448), (24, 5000)):
            with self.subTest(size=size):
                original, frames = self.frames(size)
                groups = resource_bitmap_groups(frames)
                metadata, sheet = resource_bitmap_sheet(groups[0], 0)
                member, pixels = frames[0]
                self.assertEqual((member["width"], member["height"]), size)
                self.assertEqual(len(pixels), size[0] * size[1] * 4)
                self.assertEqual(hashlib.sha256(pixels).hexdigest(), member["rgba_sha256"])
                self.assertEqual(hashlib.sha256(original).hexdigest(), member["resource_sha256"])
                self.assertLessEqual(member["preview_width"], 4064)
                self.assertLessEqual(member["preview_height"], 4052)
                self.assertLessEqual(abs(member["preview_width"] * size[1] - member["preview_height"] * size[0]), max(size))
                self.assertEqual(metadata["members"][0], member)
                with Image.open(BytesIO(sheet)) as image:
                    self.assertLessEqual(max(image.size), 4096)
                    self.assertEqual(image.getpixel((8, 32)), (0, 128, 0))
                with Image.open(BytesIO(original)) as image:
                    self.assertEqual(image.size, size)

    def test_small_originals_keep_the_existing_unscaled_overview_representation(self):
        _, frames = self.frames((24, 18))
        member = frames[0][0]
        self.assertNotIn("preview_width", member)
        self.assertNotIn("preview_height", member)
        metadata, _ = resource_bitmap_sheet(frames, 0)
        self.assertEqual(metadata["policy"], 1)

    def test_changed_original_pixels_are_still_rejected(self):
        _, frames = self.frames((24, 18))
        member, pixels = frames[0]
        with self.assertRaisesRegex(ValueError, "Bildpixel"):
            resource_bitmap_sheet([(member, bytes(len(pixels)))], 0)
