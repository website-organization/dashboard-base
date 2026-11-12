import unittest
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace

from app.mock_step_plan import case_step_plan
from app.mock_step_records import recorded_cleanup, recorded_steps
from app.mock_step_runtime import complete_step_evidence
from app.test_cases.mock_step_fixtures import phase_entry, started


class MockStepRecordCases(unittest.TestCase):
    def test_phase_completion_requires_all_actual_owned_results_and_preserves_existing_failure(self):
        for variant in ["complete", "missing", "failed", "foreign", "duplicate", "legacy", "previous_failure", "missing_case", "duplicate_case"]:
            with self.subTest(completion=variant):
                cases = [
                    SimpleNamespace(
                        slug=slug,
                        report={
                            "step_evidence_version": 1,
                            "step_evidence": [phase_entry(stage=stage, status="PASSED") for stage in case_step_plan(slug)],
                        },
                    )
                    for slug in ["target-mock-site-01", "target-mock-site-02"]
                ]
                entries = cases[0].report["step_evidence"]
                if variant == "missing":
                    entries.pop()
                elif variant == "failed":
                    entries[0]["status"] = "FAILED"
                elif variant == "foreign":
                    entries.append(phase_entry(stage="CLEANUP", status="PASSED"))
                elif variant == "duplicate":
                    entries.append(dict(entries[0]))
                elif variant == "legacy":
                    cases[0].report.pop("step_evidence_version")
                elif variant == "missing_case":
                    cases.pop()
                elif variant == "duplicate_case":
                    cases[1] = deepcopy(cases[0])
                original = deepcopy([case.report for case in cases])
                run = SimpleNamespace(
                    report={"step_evidence_version": 1, "cleanup_step": [phase_entry(stage="CLEANUP")]},
                    error="ValueError" if variant == "previous_failure" else None,
                )
                complete_step_evidence(run, cases, started + timedelta(seconds=1))
                expected = None if variant == "complete" else "ValueError" if variant == "previous_failure" else "MOCK_STEP_EVIDENCE_INCOMPLETE"
                self.assertEqual(run.error, expected)
                self.assertEqual(run.report["cleanup_step"][0]["status"], "PASSED")
                self.assertEqual([case.report for case in cases], original)
        legacy = SimpleNamespace(report={}, error=None)
        complete_step_evidence(legacy, [], started)
        self.assertEqual(legacy.report, {})
        self.assertIsNone(legacy.error)

    def test_phase_history_distinguishes_unknown_legacy_from_actual_unstarted_plan(self):
        stages = case_step_plan("target-mock-site-01")
        for report in [{}, {"step_evidence_version": True}, {"step_evidence_version": 2}]:
            with self.subTest(legacy=report):
                original = deepcopy(report)
                records = recorded_steps(report, stages)
                self.assertEqual(len(records), 14)
                self.assertTrue(all(row["status"] == "NOT_RECORDED" and row["duration_ms"] is None for row in records))
                self.assertIsNone(recorded_cleanup(report))
                self.assertEqual(report, original)
        new = {"step_evidence_version": 1, "step_evidence": [], "cleanup_step": []}
        original = deepcopy(new)
        self.assertTrue(all(row["status"] == "NOT_RUN" and row["attempts"] == 0 for row in recorded_steps(new, stages)))
        self.assertEqual(recorded_cleanup(new)["status"], "NOT_RUN")
        self.assertEqual(new, original)

    def test_phase_records_keep_actual_order_modes_and_failure_without_future_success(self):
        report = {
            "step_evidence_version": 1,
            "step_evidence": [phase_entry(status="PASSED"), phase_entry(stage="INITIAL_BUILD", status="FAILED", error="ValueError")],
        }
        original = deepcopy(report)
        records = recorded_steps(report, case_step_plan("target-mock-site-01"))
        self.assertEqual([row["status"] for row in records[:3]], ["PASSED", "FAILED", "NOT_RUN"])
        self.assertEqual(records[0]["duration_ms"], 1000)
        self.assertEqual(records[1]["error"], "ValueError")
        self.assertEqual(
            {row["id"]: row["mode"] for row in records if row["id"] in {"PAYMENT", "INVOICE"}}, {"PAYMENT": "MOCKED", "INVOICE": "PARTIAL_MOCK"}
        )
        self.assertEqual(report, original)

    def test_corrupted_or_foreign_phase_evidence_is_unknown_instead_of_false_pass(self):
        stages = case_step_plan("target-mock-site-01")
        for entries in [
            None,
            {},
            [phase_entry(status="PASSED"), phase_entry(status="PASSED")],
            [phase_entry(stage="CLEANUP", status="PASSED")],
            [phase_entry(status="PASSED", duration_ms=0)],
        ]:
            with self.subTest(corrupted=entries):
                report = {"step_evidence_version": 1, "step_evidence": entries}
                before = deepcopy(report)
                self.assertTrue(all(row["status"] == "NOT_RECORDED" for row in recorded_steps(report, stages)))
                self.assertEqual(report, before)
        for entries in [None, [phase_entry(status="PASSED")]]:
            with self.subTest(corrupted_cleanup=entries):
                report = {"step_evidence_version": 1, "cleanup_step": entries}
                self.assertEqual(recorded_cleanup(report)["status"], "NOT_RECORDED")
