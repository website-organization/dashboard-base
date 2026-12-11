from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.website_inspection_materials import mapping_sample_materials
from app.website_media_orders import mapping_media_orders
from app.website_planning_validation import validate_mapping


class MappingCompletionCases(TestCase):
    def test_explicit_design_preservation_restores_a_discarded_award_without_creating_an_ai_order(self):
        url = "https://own.invalid/award.jpg"
        catalogue = {
            "items": [
                {"id": "award", "kind": "MEDIA", "source": {"url": url}},
                {"id": "archive", "kind": "ARCHIVED_RESPONSE", "source": {"url": url}},
            ]
        }
        discarded = {
            "necessity": "UNNECESSARY",
            "treatment": "DISCARD",
            "reason": "Vermeintliche Pixelressource",
            "replacement": None,
            "execution_target": None,
            "media_work": None,
            "original_finding_resolution": None,
            "placements": [],
        }
        elements = [{"id": name, **deepcopy(discarded)} for name in ("award", "archive")]
        design = {
            "image_positions": [
                {
                    "source_reference": url,
                    "treatment": "PRESERVE",
                    "page_ids": ["company"],
                    "placement": "Einmalig nach den Profilen",
                    "instruction": "Unverändert, höchstens 150 × 135 Pixel.",
                }
            ]
        }
        orders = mapping_media_orders({"pages": []}, catalogue, elements, design)
        validate_mapping({"elements": elements}, catalogue["items"])
        award, archive = elements
        self.assertEqual(award["treatment"], "PRESERVE")
        self.assertEqual(award["placements"][0]["page_id"], "company")
        self.assertIn("150 × 135", award["placements"][0]["display_size"])
        self.assertIsNone(award["execution_target"])
        self.assertIsNone(award["media_work"])
        self.assertEqual(orders, [])
        self.assertEqual(archive, {"id": "archive", **discarded})

    def test_inspection_receives_the_actual_favicon_order_for_selection_and_review(self):
        orders = mapping_media_orders({"pages": []}, {"items": []}, [], {"favicon": "Weißes S auf blauem Quadrat"})
        original = {"id": "favicon", "kind": "MEDIA", "origins": [], "source": {"url": "https://own.invalid/icon.ico"}}
        context = {
            "round": 1,
            "results": {
                "0": {"data": {"source": {"pages": []}, "state": {}}},
                "5": {"data": {"design": {"favicon": "Weißes S auf blauem Quadrat"}}},
                "6": {"data": {"mapping": {"media_orders": orders, "elements": {"favicon": {"treatment": "REPLACE"}}}}},
            },
        }
        with patch("app.website_inspection_materials.load_original_catalogue", return_value={"items": [original]}):
            for references in (None, ["favicon"]):
                materials, images = mapping_sample_materials(context, 1, references)
                self.assertEqual(materials["media_orders"], orders)
                self.assertEqual(materials["media_orders"][0]["action"], "CREATE")
                self.assertEqual(materials["media_orders"][0]["original_reference"], "favicon")
                self.assertEqual(images, [])
