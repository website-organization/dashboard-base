import unittest
from copy import deepcopy
from datetime import timedelta

from app.mock_step_evidence import finish_step, start_step, wait_step
from app.test_cases.mock_step_fixtures import phase_entry, started


class MockStepEvidenceCases(unittest.TestCase):
    def test_phase_wait_and_resume_preserve_actual_first_start_and_original_entries(self):
        first = start_step([], "PREPARE", started)
        original = deepcopy(first)
        waiting = wait_step(first, "PREPARE", "MOCK_BROWSER_PENDING", started + timedelta(seconds=2))
        self.assertEqual(first, original)
        self.assertEqual(waiting[0]["status"], "WAITING")
        resumed = start_step(waiting, "PREPARE", started + timedelta(seconds=6))
        self.assertEqual(resumed[0]["started_at"], first[0]["started_at"])
        self.assertEqual(resumed[0]["attempts"], 2)
        self.assertIsNone(resumed[0]["wait_reason"])
        complete = finish_step(resumed, "PREPARE", "PASSED", started + timedelta(seconds=10))
        self.assertEqual(complete[0]["duration_ms"], 10000)
        self.assertEqual(complete[0]["status"], "PASSED")
        self.assertEqual(finish_step(complete, "PREPARE", "FAILED", started + timedelta(seconds=20), "ValueError"), complete)
        self.assertEqual(wait_step(complete, "PREPARE", "MOCK_BROWSER_PENDING", started + timedelta(seconds=20)), complete)

    def test_phase_failure_keeps_earlier_result_and_never_invents_unstarted_success(self):
        first = [phase_entry(status="PASSED")]
        next_step = start_step(first, "INITIAL_BUILD", started + timedelta(seconds=2))
        failed = finish_step(next_step, "INITIAL_BUILD", "FAILED", started + timedelta(seconds=4), "ValueError")
        self.assertEqual(failed[0], first[0])
        self.assertEqual(failed[1]["status"], "FAILED")
        self.assertEqual(failed[1]["duration_ms"], 2000)
        self.assertEqual(failed[1]["error"], "ValueError")
        self.assertEqual(finish_step([], "INITIAL_BUILD", "PASSED", started), [])
        self.assertEqual(wait_step([], "INITIAL_BUILD", "MOCK_BROWSER_PENDING", started), [])
        for status in ["PASSED", "FAILED", "CANCELLED"]:
            with self.subTest(terminal=status), self.assertRaises(ValueError):
                start_step([phase_entry(status=status)], "PREPARE", started)

    def test_cleanup_retry_retains_first_start_errors_and_single_terminal_result(self):
        entries = start_step([], "CLEANUP", started)
        retried = wait_step(entries, "CLEANUP", "MOCK_SCENARIO_PENDING", started + timedelta(seconds=5), "OSError")
        self.assertEqual(retried[0]["status"], "RETRYING")
        self.assertEqual(retried[0]["retry_count"], 1)
        self.assertIsNone(retried[0]["completed_at"])
        resumed = start_step(retried, "CLEANUP", started + timedelta(seconds=30))
        complete = finish_step(resumed, "CLEANUP", "PASSED", started + timedelta(minutes=1))
        self.assertEqual(len(complete), 1)
        self.assertEqual(complete[0]["duration_ms"], 60000)
        self.assertEqual(complete[0]["attempts"], 2)
        self.assertEqual(complete[0]["last_error"], "OSError")
        self.assertIsNone(complete[0]["error"])
        self.assertEqual(complete[0]["status"], "PASSED")

    def test_phase_duration_millisecond_neighbors_and_backward_clock_are_exact(self):
        for micros in [-1, 0, 1, 999, 1000, 1001, 1999, 2000, 1000999, 1001000, 1001001, 3600000001, 7200000000, 7200001000, 30123456000]:
            with self.subTest(microseconds=micros):
                entries = start_step([], "PREPARE", started)
                result = finish_step(entries, "PREPARE", "PASSED", started + timedelta(microseconds=micros))[0]
                self.assertEqual(result["duration_ms"], micros // 1000 if micros >= 0 else None)
                self.assertEqual(result["timing_error"], "CLOCK_MOVED_BACKWARDS" if micros < 0 else None)

    def test_phase_transitions_reject_unknown_states_and_overlapping_own_execution(self):
        active = [phase_entry()]
        for stage in ["FOREIGN", [], None]:
            with self.subTest(stage=stage):
                for operation in [
                    lambda stage=stage: start_step([], stage, started),
                    lambda stage=stage: finish_step([], stage, "PASSED", started),
                    lambda stage=stage: wait_step([], stage, "MOCK_BROWSER_PENDING", started),
                ]:
                    with self.assertRaises(ValueError):
                        operation()
        for status in [None, [], "RUNNING", "SKIPPED"]:
            with self.subTest(status=status), self.assertRaises(ValueError):
                finish_step(active, "PREPARE", status, started)
        with self.assertRaises(ValueError):
            start_step(active, "INITIAL_BUILD", started)
