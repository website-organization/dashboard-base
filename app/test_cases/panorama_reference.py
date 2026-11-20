from unittest import TestCase

from PIL import Image

from app.panorama_comparison import compare_panorama_image
from app.panorama_reference import panorama_reference


class PanoramaReferenceCases(TestCase):
    def setUp(self):
        self.colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (0, 255, 255), (255, 0, 255)]
        self.faces = [Image.new("RGB", (32, 32), color) for color in self.colors]

    def test_independent_reference_uses_all_six_original_directions_without_browser_or_generated_scene_labels(self):
        for yaw, pitch, index in [(0, 0, 0), (90, 0, 1), (180, 0, 2), (-90, 0, 3), (0, 90, 4), (0, -90, 5)]:
            image = panorama_reference(self.faces, {"yaw": yaw, "pitch": pitch, "hfov": 60}, (1, 1), 1)
            with self.subTest(yaw=yaw, pitch=pitch):
                self.assertEqual(image.getpixel((0, 0)), self.colors[index])
        original = Image.new("RGB", (128, 128))
        for x in range(128):
            for y in range(128):
                original.putpixel((x, y), (x * 2, y * 2, 0))
        image = panorama_reference([original] * 6, {"yaw": 0, "pitch": 0, "hfov": 90}, (3, 3), 2)
        self.assertTrue(all(abs(actual - expected) <= 2 for actual, expected in zip(image.getpixel((0, 1)), (84, 127, 0), strict=True)))

    def test_wrong_images_and_missing_or_unbounded_original_geometry_never_receive_a_positive_rendering_proof(self):
        pose = {"yaw": 0, "pitch": 0, "hfov": 45}
        actual = Image.new("RGB", (160, 100), self.colors[0])
        self.assertEqual(compare_panorama_image(actual, self.faces, pose, 1)["status"], "PASSED")
        self.assertEqual(compare_panorama_image(Image.new("RGB", (160, 100), "white"), self.faces, pose, 1)["status"], "FAILED")
        self.assertEqual(compare_panorama_image(actual, self.faces, {**pose, "yaw": 90}, 1)["status"], "FAILED")
        portrait = Image.new("RGB", (390, 900), self.colors[0])
        self.assertEqual(compare_panorama_image(portrait, self.faces, {**pose, "hfov": 20}, 1)["status"], "PASSED")
        self.assertEqual(compare_panorama_image(portrait, self.faces, {**pose, "hfov": 20, "yaw": 90}, 1)["status"], "FAILED")
        for changed, size, scale in [
            ({**pose, "yaw": float("nan")}, (160, 100), 1),
            ({**pose, "pitch": 91}, (160, 100), 1),
            (pose, (321, 100), 1),
            (pose, (160, 641), 1),
            (pose, (1, 1025), 1),
            (pose, (160, 100), 0.9),
            ({**pose, "hfov": 180}, (160, 100), 1),
        ]:
            with self.subTest(pose=changed, size=size, scale=scale), self.assertRaises(ValueError):
                panorama_reference(self.faces, changed, size, scale)
        with self.assertRaises(ValueError):
            panorama_reference(self.faces[:5], pose, (160, 100), 1)
