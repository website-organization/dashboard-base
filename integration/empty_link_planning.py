import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.original_catalogue_items import OriginalCatalogue
from app.original_catalogue_lightboxes import catalogue_lightbox_states
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.source_empty_link_decisions import approved_empty_link_omissions
from app.source_empty_links import removable_empty_links
from app.source_function_inventory import inventory_digest
from app.source_preservation import check_source_preservation
from app.website_validation import SiteValidationError
from integration.rebuild_plan_fixture import rebuild_proposal


class EmptyLinkPlanningCases(unittest.TestCase):
    def setUp(self):
        self.url = "https://own.example.invalid/unused.jpg"
        self.page = {
            "url": "https://own.example.invalid/",
            "text": ["Original"],
            "forms": [],
            "media": [],
            "language": "de",
            "links": [{"url": self.url, "text": ""}, {"url": "https://own.example.invalid/help", "text": "Hilfe"}],
            "interactive_elements": [{"tag": "a", "text": "", "parent": None, "attributes": {"rel": "lightbox", "href": self.url}}],
        }
        self.catalogue = OriginalCatalogue()
        self.catalogue.source_page(self.page, 0)
        for width in [1440, 390]:
            unavailable = {"control": 0, "url": self.url, "group": "lightbox", "reason": "EMPTY_CONTROL", "at": width, "width": 0, "height": 22}
            catalogue_lightbox_states(self.catalogue, 0, width, {"lightbox": {"policy": 1, "states": [], "unavailable": [unavailable]}})
        self.items = self.catalogue.result()["items"]
        self.candidates = removable_empty_links(self.page, 0, self.items)
        self.context = {
            "page_index": 0,
            "groups": [
                {"kind": kind, "items": [item for item in self.items if item["kind"] == kind]}
                for kind in sorted({item["kind"] for item in self.items})
            ],
            "capabilities": [],
            "removable_empty_links": self.candidates,
        }
        self.plan = rebuild_proposal(self.context)
        candidate = self.candidates[0]
        self.plan["overrides"] = [
            {
                "id": identifier,
                "action": "OMIT",
                "reason": "Leerer Bildlink ohne Bedienfläche in beiden Ansichten.",
                "implementation": "Leeren Link und sein unbedienbares Element weglassen, tatsächlichen Hilfelink erhalten.",
                "acceptance": ["Link ist vor und nach Wechsel zwischen Desktop und Mobil nicht vorhanden."],
            }
            for identifier in [*candidate["link_positions"], candidate["element_position"]]
        ]
        self.source = {"source_url": self.page["url"], "pages": [self.page]}

    def test_only_both_actual_viewports_and_empty_unambiguous_original_controls_qualify(self):
        self.assertEqual(self.candidates[0]["link_indices"], [0])
        self.assertEqual(len(self.candidates[0]["evidence"]), 2)
        mobile_missing = [item for item in self.items if not any(origin.get("width") == 390 for origin in item["origins"])]
        self.assertEqual(removable_empty_links(self.page, 0, mobile_missing), [])
        for field, value in [("text", "Bild öffnen"), ("attributes", {"rel": "lightbox", "href": self.url, "title": "Bild"})]:
            page = copy.deepcopy(self.page)
            page["interactive_elements"][0][field] = value
            self.assertEqual(removable_empty_links(page, 0, self.items), [])
        for element in [
            {"tag": "img", "parent": 0, "attributes": {}},
            copy.deepcopy(self.page["interactive_elements"][0]),
            {"tag": "a", "text": "", "parent": None, "attributes": {"href": self.url}},
        ]:
            page = copy.deepcopy(self.page)
            page["interactive_elements"].append(element)
            self.assertEqual(removable_empty_links(page, 0, self.items), [])
        visible = copy.deepcopy(self.items)
        next(item for item in visible if item["kind"] == "LIGHTBOX_UNAVAILABLE")["source"].update(width=10, height=10)
        self.assertEqual(removable_empty_links(self.page, 0, visible), [])
        self.assertEqual(removable_empty_links(self.page, 1, self.items), [])

    def test_plan_allows_only_evidenced_link_omission_with_matching_element_decision(self):
        validate_rebuild_plan(self.plan, self.context)
        without_proof = {**self.context, "removable_empty_links": []}
        with self.assertRaisesRegex(ValueError, "ersatzlos"):
            validate_rebuild_plan(self.plan, without_proof)
        for kind in ["LINK", "TEXT"]:
            changed = copy.deepcopy(self.plan)
            next(group for group in changed["groups"] if group["kind"] == kind)["action"] = "OMIT"
            with self.assertRaisesRegex(ValueError, "ersatzlos"):
                validate_rebuild_plan(changed, self.context)
        changed = copy.deepcopy(self.plan)
        changed["overrides"][-1]["action"] = "PRESERVE"
        with self.assertRaisesRegex(ValueError, "dieselbe"):
            validate_rebuild_plan(changed, self.context)
        changed["overrides"][0]["action"] = "SUPPORT_ONLY"
        with self.assertRaisesRegex(ValueError, "ersatzlos"):
            validate_rebuild_plan(changed, self.context)

    def test_preservation_requires_actual_approved_plan_and_enforces_its_omission_without_losing_other_links(self):
        review = {
            "source": self.source,
            "original_catalogue": {"kinds": {"LIGHTBOX_UNAVAILABLE": 2}},
            "rebuild_plan": {"status": "APPROVED", "build_id": 1, "generation_source_sha256": inventory_digest(self.source)},
        }
        html = (
            '<html lang="de"><meta name="viewport" content="width=device-width"><p>Original</p><a href="https://own.example.invalid/help">Hilfe</a>'
        )
        files = {"index.html": html.encode()}
        workspace = SimpleNamespace(files=lambda: files)
        with self.assertRaises(SiteValidationError):
            check_source_preservation(workspace, self.source)
        with (
            patch("app.original_catalogue_storage.load_original_catalogue", return_value={"items": self.items}),
            patch("app.source_empty_link_decisions.rebuild_generation_plan", return_value={"plan": self.plan}),
        ):
            self.assertEqual(check_source_preservation(workspace, self.source, review=review)["original_links"], "PASSED")
            files["index.html"] = (html + '<a href="' + self.url + '"></a>').encode()
            with self.assertRaises(SiteValidationError) as failure:
                check_source_preservation(workspace, self.source, review=review)
            self.assertEqual(failure.exception.feedback["issues"][0]["code"], "omitted-original-link-still-present")
            files["index.html"] = html.replace('<a href="https://own.example.invalid/help">Hilfe</a>', "").encode()
            with self.assertRaises(SiteValidationError) as failure:
                check_source_preservation(workspace, self.source, review=review)
            self.assertEqual(failure.exception.feedback["issues"][0]["link_index"], 1)
            with self.assertRaisesRegex(ValueError, "unveränderten"):
                approved_empty_link_omissions(review, {**self.source, "source_url": "https://foreign.example.invalid/"})
        self.assertEqual(approved_empty_link_omissions({**review, "rebuild_plan": {"status": "PLANNING"}}, self.source), {})
