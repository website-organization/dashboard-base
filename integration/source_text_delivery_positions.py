from copy import deepcopy
from unittest import TestCase

from app.source_text_delivery_positions import delivery_text_position_coverage, ordered_delivery_text_positions


class OrderedDeliveryTextCases(TestCase):
    def fixture(self):
        original = {"text": ["Menü", "Inhalt", "Menü"]}
        projected = {"text": [*original["text"], "Gerenderte Ergänzung"]}
        items = [
            {
                "id": identifier,
                "kind": "TEXT",
                "source": text,
                "origins": [{"page": 0, "collection": "source", "field": "text", "position": position} for position in positions],
            }
            for identifier, text, positions in [("menu", "Menü", [0, 2]), ("body", "Inhalt", [1])]
        ]
        items.append(
            {
                "id": "rendered",
                "kind": "TEXT",
                "source": "Gerenderte Ergänzung",
                "origins": [{"page": 0, "collection": "rendered", "width": 390, "field": "texts", "position": 8}],
            }
        )
        return original, projected, items, {"pages": {"0": {"text": ["rendered"]}}}

    def test_exact_order_keeps_repeated_source_occurrences_and_rendered_provenance_without_modifying_inputs(self):
        original, projected, items, projection = self.fixture()
        items.append(
            {
                "id": "contained",
                "kind": "TEXT",
                "source": "halt",
                "origins": [{"page": 0, "collection": "rendered", "width": 390, "field": "texts", "position": 9}],
            }
        )
        before = deepcopy([original, projected, items, projection])
        result = ordered_delivery_text_positions(original, projected, 0, items, projection)
        self.assertEqual([entry["original_position"] for entry in result], ["menu", "body", "menu", "rendered"])
        self.assertEqual([entry["reference"] for entry in result], ["{{text:0:0}}", "{{text:0:1}}", "{{text:0:2}}", "{{text:0:3}}"])
        self.assertEqual(result[2]["origins"], [{"page": 0, "collection": "source", "field": "text", "position": 2}])
        self.assertEqual(result[3]["origins"], items[2]["origins"])
        coverage = delivery_text_position_coverage(projected, result, items)
        self.assertEqual(coverage[0]["text_indices"], [0, 2])
        self.assertEqual(coverage[-1]["text_indices"], [1])
        self.assertEqual(coverage[-1]["kind"], "CONTAINED_TEXT")
        self.assertEqual([original, projected, items, projection], before)

    def test_changed_order_missing_position_foreign_origin_and_wrong_rendered_identifier_are_rejected(self):
        for change in ["order", "missing", "foreign", "rendered"]:
            original, projected, items, projection = self.fixture()
            if change == "order":
                projected["text"][:2] = reversed(projected["text"][:2])
            elif change == "missing":
                items[0]["origins"].pop()
            elif change == "foreign":
                items[2]["origins"][0]["page"] = 1
            else:
                projection["pages"]["0"]["text"] = ["unknown"]
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "Textaufteilung"):
                ordered_delivery_text_positions(original, projected, 0, items, projection)
