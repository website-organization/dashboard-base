import hashlib
from io import BytesIO
from unittest import TestCase

from PIL import Image, ImageDraw

from app.media_process import MediaUnavailable
from app.panorama_projection import panorama_original_faces, project_original_face


def original_face(size=(100, 100)):
    image = Image.new("RGB", size, "red")
    ImageDraw.Draw(image).rectangle((10, 10, 89, 89), fill=(20, 90, 160))
    output = BytesIO()
    image.save(output, format="PNG")
    content = output.getvalue()
    digest = hashlib.sha256(content).hexdigest()
    return {"extension": ".png", "content_type": "image/png", "sha256": digest, "source_sha256": digest}, content


class PanoramaProjectionCases(TestCase):
    def test_original_overscan_is_projected_without_reinventing_image_content_and_keeps_original_identity(self):
        metadata, content = original_face()
        projected, output = project_original_face(metadata, content, {"scale": 1.25, "size": 100})
        self.assertEqual(projected["source_sha256"], metadata["source_sha256"])
        self.assertEqual(projected["sha256"], hashlib.sha256(output).hexdigest())
        self.assertEqual(projected["content_type"], "image/webp")
        with Image.open(BytesIO(output)) as image:
            self.assertEqual(image.size, (80, 80))
            for point in [(20, 20), (40, 40), (60, 60)]:
                self.assertTrue(all(abs(actual - expected) <= 3 for actual, expected in zip(image.getpixel(point), (20, 90, 160), strict=True)))
        self.assertEqual(project_original_face(metadata, content, {"scale": 1, "size": 100}), (metadata, content))

    def test_conflicting_original_geometry_and_uncovered_or_non_square_faces_fail_without_fabricated_pixels(self):
        source = {
            "pages": [
                {
                    "panoramas": [
                        {
                            "scenes": [
                                {"faces": ["https://own-source.example.invalid/face.jpg"], "tile_scale": 1.1, "face_size": 100},
                                {"faces": ["https://own-source.example.invalid/face.jpg"], "tile_scale": 1.2, "face_size": 100},
                            ]
                        }
                    ]
                }
            ]
        }
        with self.assertRaises(MediaUnavailable):
            panorama_original_faces(source)
        metadata, content = original_face()
        for geometry in [{"scale": 0.9, "size": 100}, {"scale": float("nan"), "size": 100}, {"scale": 1.25, "size": 800}]:
            with self.subTest(geometry=geometry), self.assertRaises(MediaUnavailable):
                project_original_face(metadata, content, geometry)
        metadata, content = original_face((100, 80))
        with self.assertRaises(MediaUnavailable):
            project_original_face(metadata, content, {"scale": 1.25, "size": 100})
