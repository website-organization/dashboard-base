from unittest import TestCase

from app.rebuild_original_positions import original_capability_references


class OriginalPositionScopeCases(TestCase):
    def test_shared_item_position_on_another_page_cannot_capture_rendered_function_reference(self):
        shared = {
            "id": "own-shared-control",
            "origins": [
                {"page": 0, "collection": "source", "field": "interactive_elements", "position": 3},
                {"page": 1, "collection": "source", "field": "interactive_elements", "position": 7},
            ],
        }
        rendered = {
            "id": "own-rendered-gallery-control",
            "origins": [{"page": 1, "collection": "rendered", "field": "controls", "position": 13, "width": 1440}],
        }
        capability = {"id": "p1:control3", "kind": "CONTROL", "source": {"tag": "a", "attributes": {"id": "gallery-left"}}}
        original = {"rendered_control_positions": {"3": rendered["id"]}}
        result = original_capability_references(capability, [shared, rendered], original)
        self.assertEqual(result["original_positions"], [rendered["id"]])
        own = {"id": "own-source-control", "origins": [{"page": 1, "collection": "source", "field": "interactive_elements", "position": 3}]}
        result = original_capability_references(capability, [shared, rendered, own], original)
        self.assertEqual(result["original_positions"], [own["id"]])

    def test_foreign_page_reference_without_current_page_source_or_rendered_position_is_rejected(self):
        item = {"id": "foreign", "origins": [{"page": 0, "collection": "source", "field": "forms", "position": 0}]}
        capability = {"id": "p1:form0", "kind": "FORM", "source": {}}
        with self.assertRaisesRegex(ValueError, "keiner gesicherten Originalposition"):
            original_capability_references(capability, [item], {})
