import unittest
from copy import deepcopy

from app.mock_step_plan import case_step_plan, step_mode, step_names
from app.mock_step_values import checked_step_entries, measured_report, step_datetime
from app.test_cases.mock_step_fixtures import phase_entry, started


class MockStepValueCases(unittest.TestCase):
    def test_phase_timestamps_require_actual_timezone_and_known_measurement_version(self):
        for value in ["2026-11-12T10:00:00Z", "2026-11-12T10:00:00+00:00", "2026-11-12T11:00:00+01:00"]:
            with self.subTest(timestamp=value):
                self.assertEqual(step_datetime(value), started)
        for value in [None, {}, [], True, 1, "", "not-a-date", "2026-11-12", "2026-11-12T10:00:00", "\ud800"]:
            with self.subTest(invalid_timestamp=repr(value)), self.assertRaises(ValueError):
                step_datetime(value)
        for value in [
            None,
            [],
            "1",
            {},
            {"step_evidence_version": True},
            {"step_evidence_version": 1.0},
            {"step_evidence_version": 0},
            {"step_evidence_version": 2},
            {"step_evidence_version": "1"},
        ]:
            with self.subTest(unknown_version=value):
                self.assertFalse(measured_report(value))
        self.assertTrue(measured_report({"step_evidence_version": 1}))

    def test_phase_plan_has_exact_owned_site_steps_and_explicit_mock_boundaries(self):
        first, second = case_step_plan("target-mock-site-01"), case_step_plan("target-mock-site-02")
        self.assertEqual(len(first), 14)
        self.assertEqual(len(second), 13)
        self.assertEqual(first[-1], "RETIRE_PREVIEW")
        self.assertEqual(second, first[:-1])
        self.assertNotIn("CLEANUP", first)
        for stage in step_names:
            with self.subTest(stage=stage):
                expected = "MOCKED" if stage == "PAYMENT" else "PARTIAL_MOCK" if stage == "INVOICE" else "REAL"
                self.assertEqual(step_mode(stage), expected)
        for slug in ["demo-a", "target-mock-site-03", None, "target-mock-site-01/../other"]:
            with self.subTest(foreign_slug=slug), self.assertRaises(ValueError):
                case_step_plan(slug)

    def test_phase_entry_shape_rejects_corrupted_timing_counters_and_multiple_active_steps(self):
        base = phase_entry()
        original = deepcopy(base)
        self.assertEqual(checked_step_entries([base]), [base])
        self.assertEqual(base, original)
        samples = [
            None,
            {},
            "",
            [None],
            [True],
            [{**base, "extra": 1}],
            [{key: value for key, value in base.items() if key != "started_at"}],
            [{**base, "id": []}],
            [{**base, "id": "FOREIGN"}],
            [base, base],
            [{**base, "status": []}],
            [{**base, "status": "NOT_RUN"}],
            [{**base, "attempts": True}],
            [{**base, "attempts": 0}],
            [{**base, "retry_count": False}],
            [{**base, "retry_count": -1}],
            [{**base, "wait_reason": "two words"}],
            [{**base, "error": 1}],
            [{**base, "last_error": "x" * 81}],
            [{**base, "completed_at": "2026-11-12T10:00:01Z"}],
            [{**base, "duration_ms": 0}],
            [{**base, "timing_error": "UNKNOWN"}],
            [phase_entry(status="PASSED", duration_ms=True)],
            [phase_entry(status="PASSED", duration_ms=999)],
            [phase_entry(status="PASSED", completed_at=None)],
            [phase_entry(status="PASSED", timing_error="CLOCK_MOVED_BACKWARDS")],
            [phase_entry(), phase_entry(stage="INITIAL_BUILD")],
        ]
        for number, entries in enumerate(samples):
            with self.subTest(invalid_shape=number):
                before = deepcopy(entries)
                with self.assertRaises(ValueError):
                    checked_step_entries(entries)
                self.assertEqual(entries, before)

    def test_phase_list_limit_and_terminal_clock_reversal_never_fabricate_duration(self):
        stages = list(step_names)
        for count in [14, 15, 16]:
            with self.subTest(count=count):
                entries = [phase_entry(stage=stages[index % len(stages)], status="PASSED") for index in range(count)]
                if count > 15:
                    with self.assertRaises(ValueError):
                        checked_step_entries(entries)
                else:
                    self.assertEqual(checked_step_entries(entries), entries)
        reversed_clock = phase_entry(
            status="PASSED", completed_at="2026-11-12T09:59:59+00:00", duration_ms=None, timing_error="CLOCK_MOVED_BACKWARDS"
        )
        self.assertEqual(checked_step_entries([reversed_clock]), [reversed_clock])
        for replacement in [{"duration_ms": 0}, {"timing_error": None}]:
            with self.subTest(reversed_clock=replacement), self.assertRaises(ValueError):
                checked_step_entries([{**reversed_clock, **replacement}])
