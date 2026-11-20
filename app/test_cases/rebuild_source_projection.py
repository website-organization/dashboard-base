from copy import deepcopy
from unittest import TestCase

from app.rebuild_position_references import decode_original_positions
from app.rebuild_prompt import compact_rebuild_context, decode_original_origins, decoded_original_value
from app.rebuild_source_projection import apply_original_projection, native_original_projection, planned_original_source
from app.source_function_inventory import inventory_digest
from app.source_information_scope import source_information_scope
from app.test_cases.source_fixtures import source_page, viewport


class RebuildSourceProjectionCases(TestCase):
    def test_compact_capability_positions_preserve_exact_ids_order_repetitions_and_source_values_and_reject_unknown_indices(self):
        items = [{"id": "original-" + str(index) * 64, "source": "Originalinhalt " + str(index)} for index in range(4)]
        positions = [items[index]["id"] for index in [2, 0, 2, 3]]
        capability = {"id": "p0:control0", "source": {"text": items[1]["id"]}, "original_positions": positions}
        context = {"groups": [{"items": items}], "capabilities": [capability]}
        before = deepcopy(context)
        compact = compact_rebuild_context(context)
        actual = compact["capabilities"][0]
        self.assertEqual(actual["original_position_indices"], [2, 0, 2, 3])
        self.assertEqual(decode_original_positions(actual, compact["groups"]), positions)
        self.assertEqual(actual["source"], capability["source"])
        self.assertEqual([item["id"] for item in compact["groups"][0]["items"]], [item["id"] for item in items])
        self.assertEqual(context, before)
        for indices in [[-1], [True], [4], ["0"]]:
            with self.subTest(indices=indices), self.assertRaisesRegex(ValueError, "ungültigen"):
                decode_original_positions({"original_position_indices": indices}, compact["groups"])
        context["capabilities"][0]["original_positions"] = ["foreign"]
        with self.assertRaisesRegex(ValueError, "fremde"):
            compact_rebuild_context(context)

    def test_rendered_original_additions_reach_generation_without_mutating_or_duplicating_the_raw_source(self):
        page = source_page('<p>Original</p><button id="menu">Menü</button>')
        source = {"pages": [page]}
        raw = deepcopy(source)
        control = {"tag": "button", "attributes": {"id": "dynamic", "onclick": "openMenu()"}, "text": "Öffnen"}
        values = [
            ("TEXT", "Zusätzliche ursprüngliche Information"),
            ("LINK", {"url": page["url"] + "details", "text": "Details"}),
            ("RENDERED_CONTROL", control),
        ]
        catalogue = {
            "items": [
                {
                    "id": str(index),
                    "kind": kind,
                    "source": value,
                    "origins": [{"collection": "rendered", "page": 0, "width": width, "position": index} for width in [1440, 390]],
                }
                for index, (kind, value) in enumerate(values)
            ]
        }
        projection = native_original_projection(source, catalogue)
        projected = apply_original_projection(source, projection)
        self.assertEqual(source, raw)
        self.assertEqual(projected["pages"][0]["text"].count(values[0][1]), 1)
        self.assertEqual(projected["pages"][0]["interactive_elements"][-1]["attributes"], control["attributes"])
        self.assertEqual(projected["pages"][0]["rendered_control_positions"], {str(len(page["interactive_elements"])): "2"})
        state = {"status": "APPROVED", "projection": projection, "projection_sha256": inventory_digest(projection)}
        state["generation_source_sha256"] = inventory_digest(projected)
        self.assertEqual(planned_original_source({"source": source, "rebuild_plan": state}), projected)
        response = {"files": [{"path": "index.html", "content": viewport + "<p>Original</p><p>Zusätzliche ursprüngliche Information</p>"}]}
        review = {"source": source, "rebuild_plan": state, "response": response}
        scope = source_information_scope(review, {"path": "index.html", "source_page": 0})
        self.assertIn("Zusätzliche ursprüngliche Information", scope["texts"])
        self.assertEqual(source, raw)
        state["projection"] = {**projection, "issues": [{"reason": "changed"}]}
        with self.assertRaisesRegex(ValueError, "verändert"):
            planned_original_source({"source": source, "rebuild_plan": state})
        with self.assertRaisesRegex(ValueError, "verändert"):
            source_information_scope(review, {"path": "index.html", "source_page": 0})

    def test_compact_model_input_preserves_exact_nested_original_values_and_unmatched_capability_fields(self):
        original = {"texts": ["Vollständige Originalinformation " * 20], "controls": [{"tag": "button", "text": "Originalaktion"}]}
        item = {"id": "original-position", "source": original}
        capability = {"id": "p0:control0", "source": {"original": original, "additional": [None, 12, False, {"text": "Extra"}]}}
        context = {"groups": [{"items": [item]}], "capabilities": [capability]}
        before = deepcopy(context)
        compact = compact_rebuild_context(context)
        self.assertEqual(context, before)
        encoded = compact["capabilities"][0]["source_tree"]
        self.assertEqual(decoded_original_value(encoded, {item["id"]: item}), capability["source"])

    def test_compact_original_origins_preserve_every_page_position_viewport_and_nested_reference(self):
        origins = [
            {"page": 9, "collection": "source", "field": "catalog_states", "position": 4, "path": ["media", 2]},
            {"page": 9, "collection": "rendered", "width": 1440, "field": "media", "position": 12},
            {"page": 9, "collection": "rendered", "width": 390, "field": "media", "position": 14},
            {"page": None, "collection": "resources", "references": {"media": [1, 3]}},
        ]
        item = {"id": "original-position", "source": "Original", "origins": origins}
        context = {"groups": [{"items": [item]}], "capabilities": []}
        original = deepcopy(context)
        compact = compact_rebuild_context(context)
        self.assertEqual(context, original)
        rows = compact["groups"][0]["items"][0]["origin_rows"]
        self.assertEqual(decode_original_origins(rows, compact["origin_formats"]), origins)
