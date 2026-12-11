from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.website_mapping_batch import map_original_batch
from app.website_mapping_image_groups import expand_image_decisions, group_identical_images
from app.website_mapping_media import archived_image_aliases
from app.website_media_orders import mapping_media_orders
from app.website_planning_validation import validate_mapping


class MappingImageGroupCases(TestCase):
    def setUp(self):
        self.urls = ["https://own.invalid/one.jpg", "https://own.invalid/copy.jpg", "https://own.invalid/small.jpg"]
        self.source = {"pages": [{"url": "https://own.invalid/", "media": [{"kind": "img", "url": url} for url in self.urls]}]}
        self.images = [
            {
                "id": f"image-{i}",
                "kind": "MEDIA",
                "source": {"url": url, "alt": f"Position {i}"},
                "origins": [{"page": 0, "position": i}],
                "mapping_evidence": {"caption": f"Bild {i}"},
            }
            for i, url in enumerate(self.urls)
        ]
        self.archives = [
            {"id": f"archive-{i}", "kind": "ARCHIVED_RESPONSE", "source": {"url": url, "sha256": ("a" if i < 2 else "b") * 64}}
            for i, url in enumerate(self.urls)
        ]
        self.catalogue = {"items": [*self.images, *self.archives]}
        self.aliases = archived_image_aliases(self.catalogue)
        self.decision = {
            "necessity": "USEFUL",
            "treatment": "IMPROVE",
            "reason": "Gemeinsames Praxisfoto",
            "replacement": None,
            "execution_target": "MEDIA_PREPARATION",
            "original_finding_resolution": None,
            "media_work": {"source_url": self.urls[1], "action": "ENHANCE", "instruction": "Einmal schärfen", "expected_result": "Scharfes Foto"},
            "placements": [{"page_id": "home", "location": "Vorstellung", "display_size": "400 Pixel", "crop": None, "improvement": "Schärfen"}],
        }

    def test_only_byte_identical_images_are_grouped_with_complete_provenance(self):
        bundled, members = group_identical_images(self.catalogue, self.source, self.aliases)
        self.assertEqual(len(bundled["items"]), 5)
        self.assertEqual(set(members), {"image-0"})
        group = bundled["items"][0]
        self.assertEqual(group["origins"], [origin for item in self.images[:2] for origin in item["origins"]])
        self.assertEqual(group["byte_identical_positions"], self.images[:2])
        self.assertEqual(bundled["items"][1], self.images[2])
        again, _ = group_identical_images(self.catalogue, self.source, self.aliases)
        self.assertEqual(again, bundled)
        unverified, _ = group_identical_images(self.catalogue, self.source, {})
        self.assertEqual(unverified, self.catalogue)

    def test_mapping_assesses_group_once_and_produces_one_media_order(self):
        bundled, members = group_identical_images(self.catalogue, self.source, self.aliases)
        item = bundled["items"][0]
        context = {"design": {"pages": [{"id": "home"}]}, "source": self.source, "image_aliases": self.aliases, "phase_rules": ""}
        response = {"elements": {"image-0": deepcopy(self.decision)}, "findings": [], "corrections": []}
        with patch("app.website_mapping_batch.planning_response", return_value=response) as assess:
            mapped = map_original_batch(None, context, [item])
        passed = assess.call_args.args[3]["original_elements"]
        self.assertEqual(len(passed), 1)
        self.assertEqual(set(passed[0]["image_source_urls"]), set(self.urls[:2]))
        known = expand_image_decisions({e["id"]: e for e in mapped["elements"]}, members)
        validate_mapping({"elements": list(known.values())}, self.images[:2])
        orders = mapping_media_orders(self.source, self.catalogue, list(known.values()))
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0]["original_references"], ["image-0", "image-1"])
        known["image-0"]["placements"][0]["location"] = "Geändert"
        self.assertEqual(known["image-1"]["placements"][0]["location"], "Vorstellung")

    def test_image_elements_group_but_other_controls_remain_independent(self):
        image = {**self.images[1], "kind": "ELEMENT", "source": {"tag": "img", "attributes": {"src": "/copy.jpg"}}}
        button = {**image, "id": "button", "source": {"tag": "button", "attributes": {"poster": self.urls[0]}}}
        catalogue = {"items": [self.images[0], image, button, *self.archives]}
        bundled, members = group_identical_images(catalogue, self.source, self.aliases)
        self.assertEqual([x["id"] for x in members["image-0"]], ["image-0", "image-1"])
        self.assertIn(button, bundled["items"])
