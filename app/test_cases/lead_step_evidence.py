import copy
import unittest

from app.admin_lead_labels import lead_checks
from app.admin_lead_proof import validate_lead_proof
from app.admin_lead_steps import lead_result_checks, validate_lead_steps
from app.test_cases.lead_step_fixtures import lead_proof_fixture


class LeadStepEvidenceCases(unittest.TestCase):
    def test_lead_measured_proof_retains_exact_steps_durations_and_decoded_desktop_mobile_images(self):
        value, state = lead_proof_fixture()
        self.assertIs(validate_lead_proof(value, state, 23), value)
        checks = lead_result_checks(value)
        self.assertEqual([check["id"] for check in checks], list(lead_checks))
        self.assertEqual([check["duration_ms"] for check in checks], list(range(6)))
        self.assertEqual([check["status"] for check in checks], ["PASSED"] * 6)
        self.assertEqual([check["message"] for check in checks], [None] * 6)

    def test_lead_step_duration_types_and_individual_and_aggregate_exact_limits(self):
        value, state = lead_proof_fixture()
        for duration in [-1, True, False, 0.5, float("nan"), float("inf"), "1", None, 300_001]:
            with self.subTest(duration=duration):
                changed = copy.deepcopy(value)
                changed["steps"][0]["duration_ms"] = duration
                with self.assertRaises(ValueError):
                    validate_lead_proof(changed, state, 23)
        for duration, accepted in [(0, True), (49_999, True), (50_000, True), (50_001, False)]:
            with self.subTest(aggregate_duration=duration * 6):
                changed = copy.deepcopy(value)
                for step in changed["steps"]:
                    step["duration_ms"] = duration
                if accepted:
                    self.assertIs(validate_lead_proof(changed, state, 23), changed)
                else:
                    with self.assertRaises(ValueError):
                        validate_lead_proof(changed, state, 23)
        value.update(status="FAILED", checks=[value["checks"][0]], steps=[value["steps"][0]])
        value["steps"][0]["duration_ms"] = 300_000
        validate_lead_steps(value)

    def test_lead_step_shapes_order_duplicates_and_unknown_status_fail_closed(self):
        value, _ = lead_proof_fixture()
        original = value["steps"]
        variants = [
            None,
            {},
            "steps",
            [None],
            [[]],
            [{}],
            original + [original[-1]],
            list(reversed(original)),
            [original[0], original[0]],
            [{**original[0], "extra": True}],
            [{**original[0], "id": "foreign"}],
        ]
        variants.extend([{**original[0], "status": status}] for status in ["RUNNING", "SKIPPED", "unknown", None, [], {}])
        for steps in variants:
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                validate_lead_steps({**value, "steps": steps})

    def test_lead_failed_step_keeps_prior_success_and_skips_unexecuted_steps_without_fabricated_times(self):
        value, state = lead_proof_fixture()
        value.update(
            status="FAILED",
            error="CONTROLLED_STEP_FAILURE",
            images=[],
            checks=[value["checks"][0]],
            steps=[value["steps"][0], {**value["steps"][1], "status": "FAILED", "duration_ms": 7}],
        )
        validate_lead_proof(value, state, 23)
        checks = lead_result_checks(value)
        self.assertEqual([check["status"] for check in checks], ["PASSED", "FAILED", *["SKIPPED"] * 4])
        self.assertEqual([check["duration_ms"] for check in checks], [0, 7, None, None, None, None])
        self.assertTrue(all(check["message"] for check in checks[2:]))

    def test_lead_legacy_and_absent_browser_evidence_never_invent_durations_or_passed_steps(self):
        value, state = lead_proof_fixture()
        value.pop("steps")
        validate_lead_proof(value, state, 23)
        checks = lead_result_checks(value)
        self.assertEqual([check["status"] for check in checks], ["PASSED"] * 6)
        self.assertEqual([check["duration_ms"] for check in checks], [None] * 6)
        for proof in [None, {"checks": []}, {"checks": ["desktop_draft"]}]:
            with self.subTest(proof=proof):
                checks = lead_result_checks(proof)
                self.assertEqual(sum(check["status"] == "PASSED" for check in checks), len((proof or {}).get("checks", [])))
                self.assertTrue(all(check["status"] == "SKIPPED" or check["id"] == "desktop_draft" for check in checks))
                self.assertTrue(all(check["duration_ms"] is None for check in checks))

    def test_lead_measurements_cannot_claim_missing_success_or_continue_after_failure(self):
        value, _ = lead_proof_fixture()
        first, second = value["steps"][:2]
        variants = [
            {**value, "steps": []},
            {**value, "steps": [first]},
            {**value, "checks": []},
            {**value, "checks": list(reversed(value["checks"]))},
            {**value, "steps": [{**first, "status": "FAILED"}, second], "status": "FAILED", "checks": [second["id"]]},
        ]
        for changed in variants:
            with self.subTest(changed=changed["checks"]), self.assertRaises(ValueError):
                validate_lead_steps(changed)
