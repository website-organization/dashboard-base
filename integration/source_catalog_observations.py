import copy
from unittest import TestCase

from app.original_catalogue_catalogs import catalogue_catalog_states
from app.original_catalogue_items import OriginalCatalogue
from app.source_audit_requests import original_audit_requests
from app.source_catalog_contract import catalog_script_sha256
from app.source_catalog_observations import (
    catalog_request_digest,
    original_catalog_targets,
    refresh_catalog_observation_pages,
    validate_original_catalog_observation,
)


class SourceCatalogObservationCases(TestCase):
    def fixture(self):
        image = {"url": "https://original.example/image.png", "alt": "Own product", "width": 120, "height": 80}
        image.update(natural_width=240, natural_height=160)
        page = {
            "url": "https://original.example/products",
            "interactive_elements": [{"tag": "a", "attributes": {"href": "javascript:anw(1,'de')"}, "text": "Own category"}],
        }
        target = {
            "id": "catalog-de-1",
            "category": 1,
            "language": "de",
            "trigger": "javascript:anw(1,'de')",
            "url": "https://original.example/anwendungen-produkte.asp",
            "response_sha256": "a" * 64,
        }
        page["catalog_states"] = [
            {
                **target,
                "control": 0,
                "label": "Own category",
                "script_sha256": catalog_script_sha256,
                "bytes": 100,
                "text": ["Own product"],
                "links": [],
                "media": [{"url": image["url"]}],
            }
        ]
        state = {
            **target,
            "at": 101,
            "captured_at": 105,
            "request_body_sha256": catalog_request_digest(target),
            "texts": ["Own product"],
            "links": [],
            "media": [image],
        }
        requests = [
            {
                "url": "https://original.example/script.js",
                "method": "GET",
                "resource_type": "script",
                "status": "ARCHIVED",
                "sha256": catalog_script_sha256,
            },
            {
                "url": target["url"],
                "method": "POST",
                "resource_type": "xhr",
                "status": "ARCHIVED",
                "sha256": target["response_sha256"],
                "request_body_sha256": state["request_body_sha256"],
            },
            {"url": image["url"], "method": "GET", "resource_type": "image", "status": "ARCHIVED", "sha256": "b" * 64},
        ]
        return (
            page,
            {"policy": 1, "script_sha256": catalog_script_sha256, "script_response_sha256": catalog_script_sha256, "states": [state]},
            requests,
        )

    def test_actual_category_response_and_display_dimensions_are_bound_to_own_page_and_state(self):
        page, observation, requests = self.fixture()
        self.assertEqual(validate_original_catalog_observation(observation, requests, page, 100, 110), observation)
        self.assertEqual(original_catalog_targets(page)[0]["id"], "catalog-de-1")
        catalogue = OriginalCatalogue()
        catalogue_catalog_states(catalogue, 9, 390, {"catalog": observation})
        item = next(value for value in catalogue.result()["items"] if value["kind"] == "RENDERED_MEDIA")
        self.assertEqual(item["source"]["width"], 120)
        self.assertEqual(item["origins"][0]["page"], 9)
        self.assertIn("state", item["origins"][0])

    def test_missing_states_foreign_categories_bytes_scripts_times_and_hidden_images_are_rejected(self):
        page, observation, requests = self.fixture()
        changes = [
            ("id", "catalog-de-2"),
            ("response_sha256", "c" * 64),
            ("request_body_sha256", "d" * 64),
            ("at", 99),
            ("captured_at", 111),
            ("category", 2),
            ("media", []),
        ]
        for field, value in changes:
            changed = copy.deepcopy(observation)
            changed["states"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_original_catalog_observation(changed, requests, page, 100, 110)
        for field in ["width", "height", "natural_width", "natural_height"]:
            changed = copy.deepcopy(observation)
            changed["states"][0]["media"][0][field] = 0
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_original_catalog_observation(changed, requests, page, 100, 110)
        extra = {**requests[1], "request_body_sha256": "e" * 64}
        with self.assertRaises(ValueError):
            validate_original_catalog_observation(observation, [*requests, extra], page, 100, 110)
        for missing in [None, {**observation, "states": []}, {**observation, "script_sha256": "f" * 64}]:
            with self.subTest(value=missing), self.assertRaises(ValueError):
                validate_original_catalog_observation(missing, requests, page, 100, 110)
        for removed in range(len(requests)):
            with self.subTest(removed=removed), self.assertRaises(ValueError):
                validate_original_catalog_observation(observation, requests[:removed] + requests[removed + 1 :], page, 100, 110)

    def test_only_exact_archived_category_post_requests_are_accepted(self):
        _, _, requests = self.fixture()
        self.assertEqual(original_audit_requests(requests), requests)
        for change in [
            {"method": "DELETE"},
            {"url": "https://original.example/submit"},
            {"resource_type": "fetch"},
            {"request_body_sha256": "wrong"},
            {"sha256": "wrong"},
        ]:
            changed = {**requests[1], **change}
            with self.subTest(change=change), self.assertRaises(ValueError):
                original_audit_requests([changed])
        changed = dict(requests[1])
        changed.pop("request_body_sha256")
        with self.assertRaises(ValueError):
            original_audit_requests([changed])

    def test_only_outdated_catalog_pages_are_refreshed_and_current_other_views_retained(self):
        page, _, _ = self.fixture()
        old = {"capture_id": "own-old"}
        current = {"capture_id": "own-current", "catalog_policy": 1}
        state = {"pages": {"0": old, "1": current, "2": {"capture_id": "other"}}, "attempts": {"0": 1}, "complete": True}
        self.assertEqual(refresh_catalog_observation_pages(state, {"pages": [page, page, {}]}), ["0"])
        self.assertEqual(state["pages"], {"1": current, "2": {"capture_id": "other"}})
        self.assertEqual(state["attempts"], {})
        self.assertNotIn("complete", state)
        self.assertEqual(refresh_catalog_observation_pages(state, {"pages": [page, page, {}]}), [])
