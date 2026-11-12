import unittest
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace

from app.mock_step_plan import case_step_plan, next_case_step, website_scenario
from app.mock_step_runtime import complete_step_evidence
from app.test_cases.mock_step_fixtures import phase_entry, started


class MockStepPlanCases(unittest.TestCase):
    def test_independent_website_plans_have_own_setup_acceptance_cleanup_and_no_payment_or_live_dependency(self):
        expected = {
            "website-preview-flow": ["PREPARE", "INITIAL_BUILD", "INITIAL_MAIL", "INITIAL_ACCEPT"],
            "website-update-flow": ["PREPARE", "INITIAL_BUILD", "INITIAL_MAIL", "INITIAL_ACCEPT", "UPDATE", "UPDATED_BUILD", "UPDATED_ACCEPT"],
        }
        for scenario, stages in expected.items():
            for slug in ["target-mock-site-01", "target-mock-site-02"]:
                with self.subTest(scenario=scenario, slug=slug):
                    plan = case_step_plan(slug, scenario)
                    self.assertEqual(plan, stages)
                    self.assertFalse({"ORDER", "INVOICE", "PAYMENT", "DOMAIN", "LIVE", "UPDATED_LIVE", "RETIRE_PREVIEW"} & set(plan))
                    plan.append("CLEANUP")
                    self.assertEqual(case_step_plan(slug, scenario), stages)
                    self.assertEqual(website_scenario({"scenario": scenario}), scenario)
        self.assertEqual(website_scenario({}), "website-flow")
        for value in [None, [], True, 1, "", "lead-flow", "website-preview-flow ", "foreign-flow"]:
            with self.subTest(invalid_scenario=value), self.assertRaises(ValueError):
                case_step_plan("target-mock-site-01", value)
        for value in [None, [], True, "website-flow"]:
            with self.subTest(invalid_report=value), self.assertRaises(ValueError):
                website_scenario(value)

    def test_selected_website_successor_keeps_original_action_contract_and_skips_only_unselected_phases(self):
        scenarios = ["website-flow", "website-preview-flow", "website-update-flow"]
        for slug in ["target-mock-site-01", "target-mock-site-02"]:
            original = case_step_plan(slug)
            original_next = dict(zip(original, [*original[1:], "COMPLETE"], strict=True))
            for scenario in scenarios:
                selected = case_step_plan(slug, scenario)
                for index, current in enumerate(selected):
                    with self.subTest(scenario=scenario, slug=slug, current=current):
                        expected = selected[index + 1] if index + 1 < len(selected) else "COMPLETE"
                        self.assertEqual(next_case_step(slug, current, original_next[current], scenario), expected)
                        with self.assertRaises(ValueError):
                            next_case_step(slug, current, "FOREIGN", scenario)
                for current in set(original) - set(selected) | {"COMPLETE", "CLEANUP", "FOREIGN"}:
                    with self.subTest(excluded=current, scenario=scenario, slug=slug), self.assertRaises(ValueError):
                        next_case_step(slug, current, original_next.get(current), scenario)

    def test_short_website_completion_requires_exact_selected_owned_evidence_without_retrofitting_full_flow(self):
        for scenario in ["website-preview-flow", "website-update-flow"]:
            for variant in ["complete", "missing", "foreign_scenario", "missing_scenario", "extra_phase", "failed", "out_of_order"]:
                with self.subTest(scenario=scenario, variant=variant):
                    cases = [
                        SimpleNamespace(
                            slug=slug,
                            report={
                                "scenario": scenario,
                                "step_evidence_version": 1,
                                "step_evidence": [phase_entry(stage=stage, status="PASSED") for stage in case_step_plan(slug, scenario)],
                            },
                        )
                        for slug in ["target-mock-site-01", "target-mock-site-02"]
                    ]
                    if variant == "missing":
                        cases[0].report["step_evidence"].pop()
                    elif variant == "foreign_scenario":
                        cases[0].report["scenario"] = "website-flow"
                    elif variant == "missing_scenario":
                        cases[0].report.pop("scenario")
                    elif variant == "extra_phase":
                        cases[0].report["step_evidence"].append(phase_entry(stage="ORDER", status="PASSED"))
                    elif variant == "failed":
                        cases[0].report["step_evidence"][0]["status"] = "FAILED"
                    elif variant == "out_of_order":
                        cases[0].report["step_evidence"].reverse()
                    before = deepcopy([case.report for case in cases])
                    run = SimpleNamespace(
                        error=None,
                        report={
                            "scenario": scenario,
                            "step_evidence_version": 1,
                            "cleanup_step": [phase_entry(stage="CLEANUP")],
                        },
                    )
                    complete_step_evidence(run, cases, started + timedelta(seconds=1))
                    self.assertEqual(run.error, None if variant == "complete" else "MOCK_STEP_EVIDENCE_INCOMPLETE")
                    self.assertEqual(run.report["cleanup_step"][0]["status"], "PASSED")
                    self.assertEqual([case.report for case in cases], before)
