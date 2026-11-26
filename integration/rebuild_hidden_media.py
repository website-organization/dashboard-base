from copy import deepcopy
from unittest import TestCase

from app.rebuild_hidden_media import hidden_media_candidates
from app.rebuild_plan_protocol import validate_rebuild_plan
from integration.rebuild_plan_fixture import rebuild_proposal


class HiddenMediaPlanningCases(TestCase):
    def setUp(self):
        self.context = {
            "page_index": 0,
            "capabilities": [],
            "groups": [
                {
                    "kind": "MEDIA",
                    "items": [
                        {"id": "hidden", "kind": "MEDIA", "source": {"url": "https://source.invalid/old.gif", "initially_hidden": True}},
                        {"id": "visible", "kind": "MEDIA", "source": {"url": "https://source.invalid/photo.jpg"}},
                    ],
                },
                {
                    "kind": "RENDERED_MEDIA",
                    "items": [
                        {
                            "id": "hidden-pixels",
                            "kind": "RENDERED_MEDIA",
                            "source": {"url": "https://source.invalid/old.gif", "width": 0, "height": 0},
                            "origins": [{"width": 1440}, {"width": 390}],
                        }
                    ],
                },
            ],
        }
        self.context["groups"].append({"kind": "TEXT", "items": [{"id": "content", "kind": "TEXT", "source": "Visible visitor information"}]})
        self.context["hidden_media_candidates"] = hidden_media_candidates(self.context)

    def test_documented_omission_is_limited_to_explicit_hidden_positions(self):
        plan = rebuild_proposal(self.context)
        decision = {"action": "OMIT", "reason": "No visitor information or function in source evidence", "implementation": "Omit unused media"}
        decision["acceptance"] = ["Original files remain archived; no visitor task is removed"]
        plan["overrides"] = [{"id": identifier, **decision} for identifier in ("hidden", "hidden-pixels")]
        validate_rebuild_plan(plan, self.context)
        plan["overrides"].append({"id": "visible", **decision})
        with self.assertRaisesRegex(ValueError, "visible"):
            validate_rebuild_plan(plan, self.context)
        self.context["hidden_media_candidates"][0]["positions"].append("visible")
        with self.assertRaisesRegex(ValueError, "Originalansichten"):
            validate_rebuild_plan(plan, self.context)

    def test_visible_responsive_or_functional_media_never_becomes_an_automatic_omission_candidate(self):
        for change in ("visible", "missing-view", "known-function", "not-hidden"):
            context = deepcopy(self.context)
            if change == "visible":
                context["groups"][1]["items"][0]["source"]["width"] = 20
            elif change == "missing-view":
                context["groups"][1]["items"][0]["origins"] = [{"width": 1440}]
            elif change == "known-function":
                context["capabilities"] = [{"source": {"image": "https://source.invalid/old.gif"}}]
            else:
                context["groups"][0]["items"][0]["source"]["initially_hidden"] = False
            with self.subTest(change=change):
                self.assertEqual(hidden_media_candidates(context), [])
