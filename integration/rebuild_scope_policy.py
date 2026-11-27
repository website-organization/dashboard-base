from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.rebuild_plan_assessment import assess_rebuild_proposal
from app.rebuild_scope_policy import bound_scope_instructions, rebuild_scope_instructions
from app.source_function_inventory import inventory_digest


class RebuildScopePolicyCases(TestCase):
    def test_scoped_original_rules_reach_planning_and_changed_or_removed_rule_identity_prevents_model_execution(self):
        for materials, expected in [
            ({"map_replacements": [{"original_runtime": "UNVERIFIED_CONFIGURATION_ONLY"}]}, "fachliche Ersetzungsentscheidung"),
            ({"phase": "ORIGINAL_PLANNING"}, "ORIGINAL_PLANNING"),
        ]:
            with self.subTest(materials=materials):
                self.assert_scope_binding(materials, expected)

    def assert_scope_binding(self, materials, expected):
        context = {"page_index": 0, "groups": [], "capabilities": [], "prepared_materials": materials}
        instructions = rebuild_scope_instructions(context)
        context["scope_policy_sha256"] = inventory_digest(instructions)
        self.assertIn(expected, instructions)
        self.assertEqual(bound_scope_instructions(context), instructions)
        with patch("app.rebuild_plan_assessment.assess_source_functions", side_effect=RuntimeError("own model boundary")) as model:
            with self.assertRaisesRegex(RuntimeError, "own model boundary"):
                assess_rebuild_proposal(context)
            self.assertIn(instructions, model.call_args.args[0]["instructions"])
            for digest in [None, "a" * 64]:
                changed = deepcopy(context)
                if digest is None:
                    del changed["scope_policy_sha256"]
                else:
                    changed["scope_policy_sha256"] = digest
                model.reset_mock()
                with self.assertRaisesRegex(ValueError, "Bereichsspezifische Planungsregeln"):
                    assess_rebuild_proposal(changed)
                model.assert_not_called()
        self.assertEqual(bound_scope_instructions({}), "")
        changed = deepcopy(context)
        changed["visual_evidence"] = [{"archive_execution": {"errors": ["ORIGINAL_SCRIPT_ERROR: own failure"]}}]
        with self.assertRaisesRegex(ValueError, "Bereichsspezifische Planungsregeln"):
            bound_scope_instructions(changed)
