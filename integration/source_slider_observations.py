import copy
import hashlib
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from app.original_catalogue_items import OriginalCatalogue
from app.original_catalogue_sliders import catalogue_slider_states
from app.source_function_inventory import inventory_digest
from app.source_observation_pages import refresh_original_observation_pages
from app.source_original_display import original_display_limits, original_display_page, source_display_receipts
from app.source_slider_observations import requires_slider_observation, slider_script_sha256, validate_original_slider_observation
from app.test_cases.source_fixtures import source_page
from integration.image_quality import own_quality_image


class SourceSliderObservationCases(unittest.TestCase):
    def setUp(self):
        self.content = own_quality_image((160, 80))
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.url = "https://own.example.invalid/image.png"
        self.media = {"url": self.url, "alt": "Original", "width": 60, "height": 30, "natural_width": 160, "natural_height": 80}
        self.value = {
            "policy": 1,
            "provider": "CMS4D_SLIDER3",
            "script_sha256": slider_script_sha256,
            "states": [
                {"slider": 0, "slide": index, "total": 2, "action": "CLICK_INDICATOR", "at": index + 2, "media": [self.media]} for index in range(2)
            ],
        }
        self.requests = [
            {
                "url": "https://own.example.invalid/slider.js",
                "method": "GET",
                "resource_type": "script",
                "status": "ARCHIVED",
                "sha256": slider_script_sha256,
            }
        ]

    def test_actual_script_and_every_original_state_are_required_in_order_with_own_times_and_positive_dimensions(self):
        self.assertEqual(validate_original_slider_observation(self.value, self.requests, 1, 4), self.value)
        variants = []
        for field, replacement in [("states", self.value["states"][:1]), ("states", list(reversed(self.value["states"]))), ("policy", True)]:
            variants.append({**self.value, field: replacement})
        for mutation in ["dimensions", "time", "duplicate", "count", "action"]:
            value = copy.deepcopy(self.value)
            state = value["states"][1]
            if mutation == "dimensions":
                state["media"][0]["width"] = 0
            elif mutation == "time":
                state["at"] = 5
            elif mutation == "duplicate":
                state["slide"] = 0
            elif mutation == "count":
                state["total"] = 3
            else:
                state["action"] = "FORCED_CSS_VISIBILITY"
            variants.append(value)
        for value in variants:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_original_slider_observation(value, self.requests, 1, 4)
        with self.assertRaisesRegex(ValueError, "Originalskript"):
            validate_original_slider_observation(self.value, [{**self.requests[0], "sha256": "0" * 64}], 1, 4)

    def test_state_media_becomes_source_page_bound_catalogue_evidence_without_changing_original_image_bytes(self):
        source = {"pages": [{"url": "https://own.example.invalid/", "media": [{"url": self.url, "kind": "img"}]}]}
        catalogue = OriginalCatalogue()
        catalogue_slider_states(catalogue, 0, 1440, {"slider": self.value})
        catalogue.add("ARCHIVED_RESPONSE", {"url": self.url, "sha256": self.digest}, {"page": None, "collection": "archive"})
        captured = {**catalogue.result(), "source_sha256": inventory_digest(source)}
        review = {"source": source, "original_catalogue": {"sha256": inventory_digest(captured)}}
        asset = SimpleNamespace(
            source_url=self.url,
            path="assets/original-own.png",
            content_type="image/png",
            content=self.content,
            source_sha256=self.digest,
            sha256=self.digest,
        )
        receipts = source_display_receipts(review, captured, [asset])
        entry = {"sha256": self.digest, "original_display": receipts[self.url]}
        self.assertEqual(original_display_limits(original_display_page(review, source["pages"][0]), entry)[0], (60, 30))
        self.assertEqual(sum(item["kind"] == "SLIDER_STATE" for item in captured["items"]), 2)
        rendered = next(item for item in captured["items"] if item["kind"] == "RENDERED_MEDIA")
        self.assertEqual(len(rendered["origins"]), 2)
        self.assertTrue(all(origin["state"].startswith("slider-state-") for origin in rendered["origins"]))

    def test_policy_refresh_only_recaptures_affected_original_pages_and_invalidates_derived_catalogue(self):
        page = source_page('<div class="cms4d_slider3"><div class="slider_content"><div class="slide">Original</div></div></div>')
        self.assertTrue(requires_slider_observation(page))
        state = {"pages": {"0": {}, "1": {"slider_policy": 1}, "2": {}}, "attempts": {"0": 2, "1": 1}, "complete": True}
        progress = SimpleNamespace(state={"original_catalogue": {"sha256": "a" * 64}}, save=Mock())
        affected = refresh_original_observation_pages(progress, state, {"pages": [page, page, {"interactive_elements": []}]})
        self.assertEqual(affected, ["0"])
        self.assertEqual(set(state["pages"]), {"1", "2"})
        self.assertNotIn("0", state["attempts"])
        self.assertNotIn("complete", state)
        progress.save.assert_called_once_with("SOURCE_AUDIT", original_audit=state, original_catalogue=None, source_media_version=None)
