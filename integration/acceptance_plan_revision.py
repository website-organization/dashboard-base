from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.acceptance_report import acceptance_report, finish_check
from app.function_case_protocol import validate_function_plan
from app.function_plan_revision import compose_revision, revise_function_plan
from app.test_cases.function_case_protocol import function_case
from app.website_pipeline_state import complete_pipeline, initial_pipeline


class AcceptancePlanRevisionCases(TestCase):
    def setUp(self):
        self.inventory = {
            "pages": [
                {
                    "path": "index.html",
                    "capabilities": [
                        {"id": "p0:control0", "kind": "CONTROL", "source": {"tag": "button"}},
                        {"id": "p0:control1", "kind": "CONTROL", "source": {"tag": "button"}},
                    ],
                }
            ]
        }
        first, second = function_case(), function_case()
        first["id"], second["id"] = "retained", "changed"
        self.previous = {
            "cases": [first, second],
            "capabilities": [
                {"id": "p0:control0", "status": "CASES_REQUIRED", "reason": "First original task", "case_ids": ["retained"]},
                {"id": "p0:control1", "status": "CASES_REQUIRED", "reason": "Second original task", "case_ids": ["changed"]},
            ],
        }
        validate_function_plan(self.previous, self.inventory)

    def test_revisions_retain_exact_cases_add_missing_coverage_and_record_the_decisions(self):
        changed = deepcopy(self.previous["cases"][1])
        changed["steps"][0]["selector"] = "#new-selector"
        extra = deepcopy(changed)
        extra["id"] = "additional"
        capability = {**self.previous["capabilities"][1], "case_ids": ["changed", "additional"]}
        patch_plan = {"retained_cases": ["retained"], "remove_cases": [], "cases": [changed, extra], "capabilities": [capability]}
        original, revisions = deepcopy(self.previous), []
        with patch("app.function_plan_revision.assess_source_functions", return_value=patch_plan) as model:
            result = revise_function_plan({"instructions": "Keep original requirements"}, self.inventory, self.previous, revisions)
        self.assertEqual(result["cases"][0], original["cases"][0])
        self.assertEqual(result["cases"][1:], [changed, extra])
        self.assertEqual(result["capabilities"][0], original["capabilities"][0])
        self.assertEqual(self.previous, original)
        self.assertEqual(revisions[0]["changes"], patch_plan)
        self.assertNotEqual(revisions[0]["previous"], revisions[0]["current"])
        self.assertEqual(model.call_args.args[0]["previous_test_plan"], original)

    def test_missing_or_duplicate_decisions_and_removing_required_coverage_are_rejected(self):
        variants = [
            {"retained_cases": ["retained"], "remove_cases": [], "cases": [deepcopy(self.previous["cases"][1])], "capabilities": []},
            {"retained_cases": ["retained"], "remove_cases": [], "cases": [], "capabilities": []},
            {"retained_cases": ["retained", "changed", "changed"], "remove_cases": [], "cases": [], "capabilities": []},
            {"retained_cases": ["retained"], "remove_cases": [{"id": "changed", "reason": "No longer necessary"}], "cases": [], "capabilities": []},
        ]
        for change in variants:
            with self.subTest(change=change), self.assertRaises(ValueError):
                compose_revision(self.previous, change, self.inventory)

    def test_successful_completion_saves_final_report_and_clears_only_resolved_findings(self):
        historical = {"number": 1, "findings": {"issues": [{"code": "old-browser-failure"}]}}
        current = {"number": 2, "findings": {"issues": [{"code": "fixed-browser-failure"}]}, "phases": {"4": {"status": "RUNNING"}}}
        pipeline = {**initial_pipeline(), "round": 2, "rounds": [historical, current], "findings": current["findings"]}
        report = acceptance_report({})
        report["plan"] = {"complete": True, "identity": {"artifact": "own-final-stand"}}
        for name in report["checks"]:
            report = finish_check(report, name, "PASSED", {"own": "final evidence"})
        completed = complete_pipeline({"pipeline": pipeline, "acceptance": report})
        self.assertEqual(completed["findings"], [])
        self.assertEqual(completed["rounds"][-1]["findings"], [])
        self.assertEqual(completed["rounds"][-1]["plan"], report["plan"])
        self.assertTrue(all(entry["status"] == "PASSED" for entry in completed["rounds"][-1]["checks"].values()))
        self.assertEqual(completed["rounds"][0], historical)
        self.assertEqual(pipeline["findings"], {"issues": [{"code": "fixed-browser-failure"}]})
