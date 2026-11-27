import copy
import hashlib
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from app.original_catalogue_items import OriginalCatalogue
from app.original_catalogue_lightboxes import catalogue_lightbox_states
from app.rebuild_source_projection import apply_original_projection, native_original_projection
from app.source_function_inventory import inventory_digest
from app.source_lightbox_observations import lightbox_script_sha256, validate_original_lightbox_observation
from app.source_observation_pages import refresh_original_observation_pages
from app.source_original_display import original_display_limits, original_display_page, source_display_receipts
from app.source_state_projection import projected_original_media
from integration.image_quality import own_quality_image


class SourceLightboxObservationCases(unittest.TestCase):
    def setUp(self):
        self.content = own_quality_image((160, 80))
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.url = "https://own.example.invalid/original.png"
        self.media = {"url": self.url, "alt": "Original", "width": 80, "height": 40, "natural_width": 160, "natural_height": 80}
        self.page = {
            "url": "https://own.example.invalid/",
            "interactive_elements": [{"tag": "a", "attributes": {"href": self.url, "rel": "lightbox[gallery]"}}],
        }
        state = {"control": 0, "url": self.url, "group": "lightbox[gallery]", "action": "OPEN_LINK", "at": 2, "closed_at": 4, "media": self.media}
        self.value = {"policy": 1, "provider": "PRETTYPHOTO", "script_sha256": lightbox_script_sha256, "states": [state]}
        self.requests = [
            {
                "url": "https://own.example.invalid/viewer.js",
                "method": "GET",
                "resource_type": "script",
                "status": "ARCHIVED",
                "sha256": lightbox_script_sha256,
            },
            {"url": self.url, "method": "GET", "resource_type": "image", "status": "ARCHIVED", "sha256": self.digest},
        ]

    def test_each_own_image_control_needs_archived_script_image_bytes_actual_open_close_and_optional_expand(self):
        self.assertEqual(validate_original_lightbox_observation(self.value, self.requests, self.page, 1, 5), self.value)
        expanded = copy.deepcopy(self.value)
        expanded["states"].append({**expanded["states"][0], "at": 3, "action": "EXPAND_IMAGE", "media": {**self.media, "width": 160, "height": 80}})
        validate_original_lightbox_observation(expanded, self.requests, self.page, 1, 5)
        expanded["states"][1]["media"]["width"] = 80
        with self.assertRaisesRegex(ValueError, "Ende ihrer Animation"):
            validate_original_lightbox_observation(expanded, self.requests, self.page, 1, 5)
        for changes in [
            {"control": True},
            {"control": 1},
            {"url": self.url + "?foreign"},
            {"group": "lightbox"},
            {"at": 0},
            {"closed_at": 6},
            {"action": "EXPAND_IMAGE"},
            {"media": {**self.media, "width": 0}},
        ]:
            value = {**self.value, "states": [{**self.value["states"][0], **changes}]}
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_original_lightbox_observation(value, self.requests, self.page, 1, 5)
        for requests in [self.requests[:1], self.requests[1:]]:
            with self.assertRaises(ValueError):
                validate_original_lightbox_observation(self.value, requests, self.page, 1, 5)
        page = {**self.page, "interactive_elements": self.page["interactive_elements"] * 2}
        with self.assertRaisesRegex(ValueError, "jeden ursprünglichen"):
            validate_original_lightbox_observation(self.value, self.requests, page, 1, 5)

    def test_opened_image_bounds_bind_own_pixels_and_original_page_in_catalogue(self):
        source = {"pages": [self.page]}
        catalogue = OriginalCatalogue()
        catalogue_lightbox_states(catalogue, 0, 1440, {"lightbox": self.value})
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
        receipt = source_display_receipts(review, captured, [asset])[self.url]
        self.assertEqual(
            original_display_limits(original_display_page(review, self.page), {"sha256": self.digest, "original_display": receipt})[0], (80, 40)
        )
        self.assertEqual(sum(item["kind"] == "LIGHTBOX_STATE" for item in captured["items"]), 1)
        rendered = next(item for item in captured["items"] if item["kind"] == "RENDERED_MEDIA")
        self.assertTrue(rendered["origins"][0]["state"].startswith("lightbox-state-"))
        self.assertTrue(any("state" in placement for placement in receipt["placements"]))
        catalogue.add(
            "RENDERED_MEDIA",
            {**self.media, "width": 40, "height": 20},
            {"page": 0, "collection": "rendered", "width": 1440, "field": "media", "position": 0},
        )
        captured = {**catalogue.result(), "source_sha256": inventory_digest(source)}
        review["original_catalogue"]["sha256"] = inventory_digest(captured)
        receipt = source_display_receipts(review, captured, [asset])[self.url]
        self.assertEqual(
            original_display_limits(original_display_page(review, self.page), {"sha256": self.digest, "original_display": receipt})[0], (40, 20)
        )

    def test_observation_refresh_retains_unaffected_dated_views_and_invalidates_derived_media(self):
        state = {"pages": {"0": {}, "1": {"lightbox_policy": 1}, "2": {}}, "attempts": {"0": 2, "1": 1}, "complete": True}
        progress = SimpleNamespace(state={"original_catalogue": {"sha256": "a" * 64}}, save=Mock())
        affected = refresh_original_observation_pages(progress, state, {"pages": [self.page, self.page, {"interactive_elements": []}]})
        self.assertEqual(affected, ["0"])
        self.assertEqual(set(state["pages"]), {"1", "2"})
        self.assertNotIn("0", state["attempts"])
        self.assertNotIn("complete", state)
        progress.save.assert_called_once_with("SOURCE_AUDIT", original_audit=state, original_catalogue=None, source_media_version=None)

    def test_opened_gallery_image_stays_conditional_without_hiding_the_same_initial_image_on_another_page(self):
        source = {
            "pages": [
                {**self.page, "text": [], "links": [], "media": []},
                {"url": "https://own.example.invalid/other", "text": [], "links": [], "media": [], "interactive_elements": []},
            ]
        }
        catalogue = OriginalCatalogue()
        catalogue_lightbox_states(catalogue, 0, 1440, {"lightbox": self.value})
        catalogue.add("RENDERED_MEDIA", self.media, {"page": 1, "collection": "rendered", "width": 1440, "field": "media", "position": 0})
        captured = catalogue.result()
        projection = native_original_projection(source, captured)
        identifiers = [projection["pages"][str(index)]["media"][0] for index in range(2)]
        self.assertEqual(identifiers[0], identifiers[1])
        value = projection["values"][identifiers[0]]
        self.assertTrue(projected_original_media(value, 0)["initially_hidden"])
        self.assertNotIn("initially_hidden", projected_original_media(value, 1))
        original = apply_original_projection(source, projection)
        self.assertTrue(original["pages"][0]["media"][0]["initially_hidden"])
        self.assertNotIn("initially_hidden", original["pages"][1]["media"][0])
        with self.assertRaises(ValueError):
            projected_original_media({**value, "initially_hidden_pages": [True]}, 0)
