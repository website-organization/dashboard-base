import copy
import hashlib
import unittest
from types import SimpleNamespace

from app.original_catalogue_items import OriginalCatalogue
from app.original_catalogue_lightboxes import catalogue_lightbox_states
from app.source_audit_reconciliation import reconcile_original_view
from app.source_function_inventory import inventory_digest
from app.source_lightbox_observations import lightbox_script_sha256, validate_original_lightbox_observation
from app.source_original_display import source_display_receipts
from integration.image_quality import own_quality_image


class UnavailableOriginalLightboxCases(unittest.TestCase):
    def setUp(self):
        self.empty = "https://own.example.invalid/unused.jpg"
        self.url = "https://own.example.invalid/visible.jpg"
        self.content = own_quality_image((160, 80))
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.page = {
            "url": "https://own.example.invalid/",
            "text": [],
            "links": [],
            "media": [],
            "title": "Original",
            "interactive_elements": [
                {"tag": "a", "text": "", "parent": None, "attributes": {"rel": "lightbox", "href": self.empty}},
                {"tag": "a", "text": "", "parent": None, "attributes": {"rel": "lightbox", "href": self.url}},
                {"tag": "img", "text": "", "parent": 1, "attributes": {"src": self.url}},
            ],
        }
        self.value = {
            "policy": 1,
            "provider": "PRETTYPHOTO",
            "script_sha256": lightbox_script_sha256,
            "unavailable": [{"control": 0, "url": self.empty, "group": "lightbox", "reason": "EMPTY_CONTROL", "at": 2, "width": 0, "height": 0}],
            "states": [
                {
                    "control": 1,
                    "url": self.url,
                    "group": "lightbox",
                    "action": "OPEN_LINK",
                    "at": 3,
                    "closed_at": 4,
                    "media": {"url": self.url, "alt": "", "width": 80, "height": 40, "natural_width": 160, "natural_height": 80},
                }
            ],
        }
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

    def test_empty_original_control_is_accounted_for_without_skipping_the_actual_image_or_inventing_geometry(self):
        self.assertEqual(validate_original_lightbox_observation(self.value, self.requests, self.page, 1, 5), self.value)
        for changes in [
            {"width": 1, "height": 1},
            {"width": -1},
            {"at": 6},
            {"reason": "HIDDEN_CONTROL"},
            {"control": 1, "url": self.url},
            {"control": True},
        ]:
            value = {**self.value, "unavailable": [{**self.value["unavailable"][0], **changes}]}
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_original_lightbox_observation(value, self.requests, self.page, 1, 5)
        for changes in [{"states": []}, {"unavailable": []}, {"unavailable": self.value["unavailable"] * 2}]:
            with self.assertRaises(ValueError):
                validate_original_lightbox_observation({**self.value, **changes}, self.requests, self.page, 1, 5)
        changed = copy.deepcopy(self.value)
        changed["unavailable"][0]["at"] = 4
        with self.assertRaisesRegex(ValueError, "zeitliche"):
            validate_original_lightbox_observation(changed, self.requests, self.page, 1, 5)

    def test_labelled_or_nested_source_content_cannot_be_discarded_as_an_empty_control(self):
        for attributes in [{"title": "Open image"}, {"aria-label": "Open image"}]:
            page = copy.deepcopy(self.page)
            page["interactive_elements"][0]["attributes"].update(attributes)
            with self.assertRaisesRegex(ValueError, "beschrifteter"):
                validate_original_lightbox_observation(self.value, self.requests, page, 1, 5)
        page = copy.deepcopy(self.page)
        page["interactive_elements"][0]["text"] = "Open image"
        with self.assertRaises(ValueError):
            validate_original_lightbox_observation(self.value, self.requests, page, 1, 5)
        page["interactive_elements"][0]["text"] = ""
        page["interactive_elements"].append({"tag": "span", "text": "Open", "attributes": {}, "parent": 0})
        with self.assertRaises(ValueError):
            validate_original_lightbox_observation(self.value, self.requests, page, 1, 5)

    def test_unavailable_original_is_a_visible_finding_and_catalogue_position_without_a_display_size_receipt(self):
        catalogue = OriginalCatalogue()
        catalogue_lightbox_states(catalogue, 0, 1440, {"lightbox": self.value})
        source = {"pages": [self.page]}
        assets = []
        for number, url in enumerate([self.empty, self.url]):
            catalogue.add("ARCHIVED_RESPONSE", {"url": url, "sha256": self.digest}, {"page": None, "collection": "archive", "position": number})
            assets.append(
                SimpleNamespace(
                    source_url=url,
                    path=f"assets/original-{number}.png",
                    content_type="image/png",
                    content=self.content,
                    source_sha256=self.digest,
                    sha256=self.digest,
                )
            )
        captured = {**catalogue.result(), "source_sha256": inventory_digest(source)}
        review = {"source": source, "original_catalogue": {"sha256": inventory_digest(captured)}}
        self.assertEqual(set(source_display_receipts(review, captured, assets)), {self.url})
        self.assertEqual(sum(item["kind"] == "LIGHTBOX_UNAVAILABLE" for item in captured["items"]), 1)
        document = {"title": "Original", "language": "", "texts": [], "links": [], "media": [], "controls": [], "frames": []}
        findings = reconcile_original_view(self.page, {"document": document, "requests": self.requests, "errors": [], "lightbox": self.value})
        self.assertEqual([entry["value"] for entry in findings if entry["kind"] == "ORIGINAL_CONTROL_EMPTY"], self.value["unavailable"])
