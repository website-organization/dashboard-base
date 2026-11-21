from unittest import TestCase

from app.media_missing_image import missing_image_body, missing_image_response
from app.rebuild_missing_images import missing_image_decisions
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.source_missing_images import missing_image_urls
from integration.rebuild_plan_fixture import rebuild_proposal


class MissingImagePlanningCases(TestCase):
    def setUp(self):
        self.url = "https://source.example.invalid/cmsimage.asp?id=8&fkt=2"
        response = missing_image_response(self.url, "text/html", missing_image_body)
        self.responses = {self.url: response}
        self.media = {"url": self.url, "kind": "img", "alt": "", "empty_failed_fallback": True}
        self.page = {"media": [self.media]}
        rendered = {"url": self.url, "alt": "", "width": 0, "height": 0, "natural_width": 0, "natural_height": 0}
        self.items = [
            {"id": "image", "kind": "MEDIA", "source": self.media},
            {"id": "pixels", "kind": "RENDERED_MEDIA", "source": rendered, "origins": [{"width": 390}, {"width": 1440}]},
            {"id": "archive", "kind": "RESOURCE", "source": {"url": self.url, "response": {**response, "status": "CAPTURED"}}},
            {"id": "neighbor", "kind": "MEDIA", "source": {"url": self.url + "0"}},
        ]

    def test_changed_response_content_visible_pixels_labels_or_missing_viewport_disable_omission(self):
        self.assertEqual(missing_image_decisions(self.page, self.items, self.responses)[0]["empty_positions"], ["image", "pixels"])
        for key, value in [("alt", "Product"), ("width", 16), ("natural_width", 16)]:
            rendered = {**self.items[1], "source": {**self.items[1]["source"], key: value}}
            self.assertEqual(missing_image_decisions(self.page, [self.items[0], rendered, self.items[2]], self.responses), [])
        for origins in [[{"width": 390}], [{"width": 1440}]]:
            subset = [self.items[0], {**self.items[1], "origins": origins}, self.items[2]]
            self.assertEqual(missing_image_decisions(self.page, subset, self.responses), [])
        self.items[2]["source"]["response"]["sha256"] = "0" * 64
        self.assertEqual(missing_image_decisions(self.page, self.items, self.responses), [])
        self.assertEqual(missing_image_urls({"source": {"pages": [self.page]}}), set())

    def test_only_the_confirmed_positions_can_be_explicitly_omitted(self):
        decisions = missing_image_decisions(self.page, self.items, self.responses)
        groups = [{"kind": kind, "items": [item for item in self.items if item["kind"] == kind]} for kind in ("MEDIA", "RENDERED_MEDIA", "RESOURCE")]
        context = {"page_index": 0, "groups": groups, "capabilities": [], "removable_failed_images": decisions}
        plan = rebuild_proposal(context)
        override = {"id": "image", "action": "OMIT", "reason": "Originalfehler", "implementation": "Bildplatz entfernen", "acceptance": ["Prüfen"]}
        plan["overrides"] = [override, {**override, "id": "pixels"}]
        validate_rebuild_plan(plan, context)
        plan["overrides"].append({**override, "id": "neighbor"})
        with self.assertRaisesRegex(ValueError, "neighbor"):
            validate_rebuild_plan(plan, context)
