import json
from copy import deepcopy
from unittest import TestCase

from app.rebuild_archive_tables import compact_archive_groups, record_table, restored_archive_groups, table_records
from app.rebuild_prompt import compact_rebuild_context
from app.rebuild_scope_policy import bound_scope_instructions, rebuild_scope_instructions
from app.source_function_inventory import inventory_digest


class RebuildArchiveTableCases(TestCase):
    def test_responsive_measurements_repeat_only_on_consecutive_pages_with_identical_order_and_sizes(self):
        desktop = {"viewport": 1440, "width": 800, "height": 400, "position": "desktop-" + "a" * 64}
        mobile = {"viewport": 390, "width": 340, "height": 170, "position": "mobile-" + "b" * 64}
        rows = [{"page": page, **size} for page in [0, 1, 3, 4] for size in [desktop, mobile]]
        rows.extend([{"page": 5, **mobile}, {"page": 5, **desktop}, {"page": 6, **mobile, "width": 310}])
        materials = {"media": [{"path": "original.png", "original_display": {"policy": 1, "placements": rows}}]}
        context = {**self.fixture(), "prepared_materials": materials}
        original = deepcopy(context)
        packed = compact_rebuild_context(context)["prepared_materials"]["media"][0]["original_display"]
        ranges = packed["placement_page_ranges"]
        self.assertEqual([(item["first_page"], item["last_page"]) for item in ranges], [(0, 1), (3, 4), (5, 5), (6, 6)])
        self.assertEqual([r["measurements"] for r in ranges], [[desktop, mobile], [desktop, mobile], [mobile, desktop], [{**mobile, "width": 310}]])
        self.assertEqual(context, original)

    def fixture(self):
        responses = []
        assignments = []
        for index in range(30):
            identifier = "archived-response-" + str(index).zfill(64)
            source = {"resource_key": str(index).zfill(64), "url": f"https://own.example.invalid/Ärzte/{index}", "size": index}
            responses.append({"id": identifier, "kind": "ARCHIVED_RESPONSE", "source": source, "origins": [{"page": None, "position": index}]})
            assignments.append({"id": identifier, "owner_pages": [index, index + 1], "source_positions_sha256": str(index).zfill(64)})
        integrity = {"verification": "Unveränderter vollständiger Nachweis", "assignments": assignments, "unavailable_document_references": []}
        groups = [
            {"kind": "ARCHIVED_RESPONSE", "positions": 30, "items": responses},
            {"kind": "ARCHIVE_INTEGRITY", "positions": 1, "items": [{"id": "integrity", "source": integrity, "origins": [{"page": None}]}]},
            {"kind": "UNAVAILABLE_DOCUMENT", "items": [{"id": "missing", "source": {"status": 404, "url": "https://own.invalid/missing"}}]},
        ]
        return {"page_index": None, "groups": groups, "capabilities": [], "archive_table_policy": 1}

    def test_complete_archive_values_assignment_order_and_origins_round_trip_without_mutating_native_context(self):
        context = self.fixture()
        before = deepcopy(context)
        packed = compact_archive_groups(context["groups"])
        self.assertLess(len(json.dumps(packed)), len(json.dumps(context["groups"])))
        self.assertEqual(restored_archive_groups(packed), context["groups"])
        self.assertEqual(context, before)
        self.assertNotIn("source", packed[0]["items"][0])
        self.assertEqual(table_records(packed[0]["source_columns"])[-1], context["groups"][0]["items"][-1]["source"])
        assignments = table_records(packed[1]["items"][0]["source"]["assignment_columns"])
        self.assertEqual(assignments, context["groups"][1]["items"][0]["source"]["assignments"])
        self.assertEqual(packed[2], context["groups"][2])

    def test_only_explicit_policy_changes_prompt_encoding_and_binds_complete_decoding_rules(self):
        context = self.fixture()
        context["scope_policy_sha256"] = inventory_digest(rebuild_scope_instructions(context))
        self.assertIn("jede Zeile vollständig", bound_scope_instructions(context))
        packed = compact_rebuild_context(context)
        original = compact_rebuild_context({key: value for key, value in context.items() if key != "archive_table_policy"})
        self.assertEqual(restored_archive_groups(packed["groups"]), original["groups"])
        self.assertNotIn("source_columns", original["groups"][0])
        changed = {key: value for key, value in context.items() if key != "archive_table_policy"}
        with self.assertRaisesRegex(ValueError, "Planungsregeln"):
            bound_scope_instructions(changed)

    def test_missing_duplicate_or_conflicting_columns_and_unequal_position_counts_fail_closed(self):
        packed = compact_archive_groups(self.fixture()["groups"])
        for mutation in ["missing-cell", "duplicate-field", "missing-position", "conflicting-source"]:
            changed = deepcopy(packed)
            if mutation == "missing-cell":
                changed[0]["source_columns"]["rows"][0].pop()
            elif mutation == "duplicate-field":
                changed[0]["source_columns"]["fields"][0] = changed[0]["source_columns"]["fields"][1]
            elif mutation == "missing-position":
                changed[0]["items"].pop()
            else:
                changed[0]["items"][0]["source"] = {"invented": True}
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                restored_archive_groups(changed)
        for records in [[], [{}], [{"one": 1}, {"two": 2}], ["untrusted", {}]]:
            self.assertIsNone(record_table(records))
