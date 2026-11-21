from copy import deepcopy
from unittest import TestCase

from app.function_bound_schema import bound_function_plan_schema
from app.function_plan_schema import function_plan_schema


class FunctionBoundSchemaCases(TestCase):
    def test_embedded_frame_page_cannot_request_a_full_tour_or_foreign_capability_in_its_structured_response(self):
        inventory = {"pages": [{"path": "pages/page-4.html", "capabilities": [{"id": "p3:control0", "kind": "CONTROL"}]}]}
        original = deepcopy(inventory)
        schema = bound_function_plan_schema(inventory)
        capabilities = schema["properties"]["capabilities"]
        self.assertEqual(capabilities["items"]["properties"]["id"]["enum"], ["p3:control0"])
        self.assertEqual((capabilities["minItems"], capabilities["maxItems"]), (1, 1))
        case = schema["properties"]["cases"]["items"]["properties"]
        self.assertEqual(case["path"]["enum"], ["pages/page-4.html"])
        choices = case["steps"]["items"]["anyOf"]
        self.assertEqual(len(choices), 1)
        self.assertNotIn("tour", choices[0]["properties"]["kind"]["enum"])
        self.assertEqual(inventory, original)

    def test_real_original_tour_steps_accept_only_their_exact_own_panorama_identifiers_without_mutating_generic_schema(self):
        before = function_plan_schema()
        inventory = {"pages": [{"path": "pages/page-9.html", "capabilities": [{"id": "p8:panorama0", "kind": "PANORAMA"}]}]}
        schema = bound_function_plan_schema(inventory)
        choices = schema["properties"]["cases"]["items"]["properties"]["steps"]["items"]["anyOf"]
        self.assertEqual(len(choices), 2)
        self.assertNotIn("tour", choices[0]["properties"]["kind"]["enum"])
        self.assertEqual(choices[1]["properties"]["kind"]["enum"], ["tour"])
        self.assertEqual(choices[1]["properties"]["value"]["enum"], ["p8:panorama0"])
        self.assertEqual(function_plan_schema(), before)
