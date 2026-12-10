from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.source_audit_storage import store_original_audit
from app.source_document_intents import prepare_document_intents
from app.source_intent_observations import capture_complete, validate_function_intents
from app.source_page_browser import prepare_page_document_browser
from app.test_cases.source_fixtures import source_page


def intent_observation(controls):
    return {
        "policy": 2,
        "scope": "FUNCTION_INTENT",
        "execution_verified": False,
        "functions": [
            {"control": index, "status": "UNRESOLVED", "intended_behavior": None, "evidence": deepcopy(control)}
            for index, control in enumerate(controls)
        ],
        "complete": True,
        "states": [],
        "pending": 0,
        "continuation": [],
        "observed": [],
        "queued": [],
        "omitted": 0,
        "previous_sha256": None,
        "limitations": ["FUNCTION_INTENT_ONLY", "NO_ORIGINAL_EXECUTION_PROOF", "UNRESOLVED_INTENTS_REQUIRE_SOURCE_INTERPRETATION"],
    }


class SourceIntentCaptureCases(TestCase):
    def test_function_intents_keep_unknown_behavior_and_require_exact_control_evidence(self):
        controls = [{"tag": "button", "attributes": {"onclick": "openProduct(7)"}, "text": "Produkt"}]
        value = intent_observation(controls)
        self.assertEqual(validate_function_intents(value, {"controls": controls}), value)
        for field, replacement in (("execution_verified", True), ("functions", []), ("states", [{}])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_function_intents({**value, field: replacement}, {"controls": controls})
        forged = deepcopy(value)
        forged["functions"][0]["evidence"]["attributes"]["onclick"] = "differentProduct()"
        with self.assertRaises(ValueError):
            validate_function_intents(forged, {"controls": controls})

    def test_intent_summary_collects_browser_content_without_comparison_or_claimed_execution(self):
        page = source_page('<p>Visible</p><p style="display:none">Hidden original content</p>')
        page["document_sha256"] = "d" * 64
        document = {
            "title": page["title"],
            "language": page.get("language", ""),
            "texts": ["Visible", "New rendered content"],
            "links": [],
            "media": [],
            "controls": [],
            "frames": [],
        }
        views = [
            (
                {
                    "width": width,
                    "document": document,
                    "requests": [],
                    "errors": [],
                    "screenshot": {"sha256": "a" * 64},
                    "interactions": intent_observation([]),
                },
                b"own screenshot",
            )
            for width in (1440, 390)
        ]
        with (
            patch("app.source_audit_storage.original_audit_rows", return_value=[]),
            patch("app.source_audit_storage.save_artifact_record"),
            patch("app.source_audit_storage.artifact_storage_size", return_value=0),
        ):
            summary = store_original_audit(1, "b" * 64, 0, {"id": "c" * 32}, page, views)
        self.assertTrue(capture_complete(summary))
        self.assertFalse(summary["interaction_complete"])
        self.assertFalse(summary["execution_verified"])
        kinds = {finding["kind"] for finding in summary["findings"]}
        self.assertNotIn("CAPTURED_TEXT_NOT_RENDERED", kinds)
        self.assertEqual(kinds, set())
        self.assertIn("Hidden original content", page["text"])

    def test_booklet_intent_uses_saved_configuration_and_never_starts_browser_navigation(self):
        url, image = "https://own.example.invalid/booklet/", "https://own.example.invalid/page.jpg"
        document = {
            "url": url,
            "status": "FLIP_PDF",
            "pages": 1,
            "page_image_candidates": [image],
            "actions": [],
            "document_sha256": "a" * 64,
            "config": url + "config.js",
        }
        progress = SimpleNamespace(
            state={
                "source_intent_policy": 1,
                "linked_booklets": {"archive_identity": "b" * 64, "documents": {url: document}, "resources": {image: {"sha256": "c" * 64}}},
            }
        )
        progress.save = lambda stage, **values: progress.state.update(values)
        with patch("app.source_page_browser.prepare_booklet_browser") as browser:
            prepare_page_document_browser(progress, None, "booklet")
        browser.assert_not_called()
        evidence = progress.state["linked_booklet_browser"]["pages"][url]
        self.assertEqual(evidence["evidence"]["actions"], [])
        self.assertEqual(evidence["evidence"]["page_image_candidates"], [image])
        self.assertFalse(evidence["execution_verified"])
        self.assertNotIn("navigation_verified", evidence)

    def test_model_intent_keeps_declared_information_without_fabricated_browser_results(self):
        url = "https://own.example.invalid/model/"
        progress = SimpleNamespace(
            state={
                "linked_model_documents": {
                    "archive_identity": "a" * 64,
                    "documents": {url: {"document_sha256": "b" * 64, "model_information": {"name": "Own model"}}},
                }
            }
        )
        progress.save = lambda stage, **values: progress.state.update(values)
        with patch("app.source_page_browser.document_bindings", return_value={url: "c" * 64}):
            result = prepare_document_intents(progress, "model")
        self.assertEqual(result["pages"][url]["evidence"]["model_information"]["name"], "Own model")
        self.assertNotIn("model_responses", result["pages"][url])
        self.assertFalse(result["execution_verified"])
