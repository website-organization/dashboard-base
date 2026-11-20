import copy
import hashlib
from io import BytesIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from PIL import Image, ImageDraw

from app.image_quality_cache import image_quality_policy, selected_image
from app.media_process import MediaUnavailable
from app.panorama_detail_evidence import validate_panorama_details
from app.panorama_detail_restoration import restore_panorama_details
from app.panorama_restoration_coordinates import panorama_restoration_coordinates


class PanoramaDetailRestorationCases(TestCase):
    def setUp(self):
        self.original = self.image((1500, 1500), (60, 100, 140))
        self.proposal = {"left": 4000, "top": 4000, "right": 6000, "bottom": 6000, "subject": "Decorative shapes", "contains_factual_text": False}
        self.proposal["outline"] = [[4200, 4200], [5800, 4200], [5800, 5800], [4200, 5800]]

    def image(self, size, color):
        stream = BytesIO()
        Image.new("RGB", size, color).save(stream, format="PNG")
        return stream.getvalue()

    def prepared(self):
        image = Image.new("RGB", (1254, 1254), (70, 120, 150))
        ImageDraw.Draw(image).line((627, 0, 627, 1253), fill=(240, 240, 240), width=10)
        stream = BytesIO()
        image.save(stream, format="PNG")
        restore = Mock(return_value=stream.getvalue())
        with (
            patch("app.panorama_detail_restoration.image_quality_call", return_value={"regions": [self.proposal]}),
            patch("app.panorama_detail_restoration.compare_restoration", return_value=True),
        ):
            content, receipt = restore_panorama_details(self.original, restore)
        restore.assert_called_once()
        return SimpleNamespace(
            policy=image_quality_policy,
            assessment={"decision": "RESTORE", "kind": "PHOTO", "detail_restoration": receipt},
            content=content,
            sha256=hashlib.sha256(content).hexdigest(),
        )

    def test_planning_coordinates_map_normalized_bounds_to_actual_pixels_without_reinterpreting_or_modifying_the_receipt(self):
        record = self.prepared()
        original = copy.deepcopy(record.assessment)
        value = panorama_restoration_coordinates(record, self.original)
        self.assertEqual(value["coordinate_system"], "NORMALIZED_IMAGE_0_10000")
        self.assertEqual(value["space"], "SELECTED_ORIGINAL_FACE_BEFORE_PROJECTION")
        self.assertEqual(value["size"], [1500, 1500])
        self.assertEqual(value["regions"][0]["pixel_bounds"], [600, 600, 900, 900])
        self.assertEqual(value["regions"][0]["actual_patch_box"], [600, 600, 900, 900])
        self.assertEqual(value["regions"][0]["pixel_outline"], [[630, 630], [870, 630], [870, 870], [630, 870]])
        self.assertEqual(value["selected_sha256"], record.sha256)
        self.assertEqual(record.assessment, original)
        for mutation in ["source", "size", "coordinates"]:
            changed = copy.deepcopy(record)
            if mutation == "source":
                changed.assessment["detail_restoration"]["source_sha256"] = "0" * 64
            elif mutation == "size":
                changed.assessment["detail_restoration"]["size"] = [10000, 10000]
            else:
                changed.assessment["detail_restoration"]["regions"][0]["right"] = 10001
            with self.subTest(mutation=mutation), self.assertRaises(MediaUnavailable):
                panorama_restoration_coordinates(changed, self.original)

    def test_localized_generated_detail_keeps_original_resolution_and_every_unmodified_pixel_including_cube_edges(self):
        record = self.prepared()
        extension, content, size = selected_image(record, self.original)
        self.assertEqual((extension, size), (".png", (1500, 1500)))
        with Image.open(BytesIO(content)) as image:
            self.assertEqual(image.getpixel((0, 0)), (60, 100, 140))
            self.assertEqual(image.getpixel((599, 750)), (60, 100, 140))
            self.assertEqual(image.getpixel((600, 750)), (60, 100, 140))
            self.assertEqual(image.getpixel((615, 750)), (60, 100, 140))
            self.assertNotEqual(image.getpixel((750, 750)), (60, 100, 140))
            self.assertEqual(image.getpixel((670, 750)), (60, 100, 140))
            self.assertEqual(image.getpixel((1499, 1499)), (60, 100, 140))
        with patch("app.panorama_detail_restoration.image_quality_call") as model:
            validate_panorama_details(record, self.original)
        model.assert_not_called()

    def test_changed_pixels_outside_detail_or_another_source_or_technical_kind_cannot_reuse_the_receipt(self):
        record = self.prepared()
        with Image.open(BytesIO(record.content)) as image:
            image.putpixel((15, 15), (255, 0, 0))
            stream = BytesIO()
            image.save(stream, format="PNG")
            changed = copy.deepcopy(record)
            changed.content, changed.sha256 = stream.getvalue(), hashlib.sha256(stream.getvalue()).hexdigest()
            changed.assessment["detail_restoration"]["output_pixels_sha256"] = hashlib.sha256(image.tobytes()).hexdigest()
        with self.assertRaisesRegex(MediaUnavailable, "geschützte Originalpixel"):
            validate_panorama_details(changed, self.original)
        with self.assertRaisesRegex(MediaUnavailable, "anderen Original"):
            validate_panorama_details(record, self.image((1500, 1500), (60, 100, 141)))
        changed = copy.deepcopy(record)
        changed.assessment["kind"] = "TECHNICAL"
        with self.assertRaisesRegex(MediaUnavailable, "fotografische"):
            validate_panorama_details(changed, self.original)

    def test_factual_text_whole_room_cube_edges_overlap_and_failed_full_fidelity_never_become_a_valid_detail_restoration(self):
        proposals = [
            [{**self.proposal, "contains_factual_text": True}],
            [{**self.proposal, "left": 0, "top": 0, "right": 10000, "bottom": 10000}],
            [{**self.proposal, "left": 0, "right": 2000}],
            [self.proposal, self.proposal],
        ]
        for regions in proposals:
            restore = Mock()
            with (
                self.subTest(regions=regions),
                patch("app.panorama_detail_restoration.image_quality_call", return_value={"regions": regions}),
                self.assertRaises(MediaUnavailable),
            ):
                restore_panorama_details(self.original, restore)
            restore.assert_not_called()
        with (
            patch("app.panorama_detail_restoration.image_quality_call", return_value={"regions": [self.proposal]}),
            patch("app.panorama_detail_restoration.compare_restoration", return_value=False),
            self.assertRaisesRegex(MediaUnavailable, "ursprüngliche Farben und Bildinformationen"),
        ):
            restore_panorama_details(self.original, Mock(return_value=self.image((1254, 1254), (70, 120, 150))))
        with (
            patch("app.panorama_detail_restoration.image_quality_call", return_value={"regions": [self.proposal]}),
            patch("app.panorama_detail_restoration.compare_restoration", side_effect=[True, False]),
            self.assertRaisesRegex(MediaUnavailable, "vollständigen unabhängigen Originalvergleich"),
        ):
            restore_panorama_details(self.original, Mock(return_value=self.image((1254, 1254), (70, 120, 150))))
        for size in [(900, 900), (1254, 1200)]:
            with (
                self.subTest(size=size),
                patch("app.panorama_detail_restoration.image_quality_call", return_value={"regions": [self.proposal]}),
                self.assertRaisesRegex(MediaUnavailable, "unverzerrte quadratische Auflösung"),
            ):
                restore_panorama_details(self.original, Mock(return_value=self.image(size, (70, 120, 150))))
